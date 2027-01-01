/** LayerFS host mounts as `/wt` session worktrees and `omp worktree` inventory. */
import * as fs from "node:fs/promises";
import * as path from "node:path";
import * as vcs from "@oh-my-pi/pi-natives/vcs";
import { getWorktreeDir, hashPath, resolveEquivalentPath } from "@oh-my-pi/pi-utils";
import type { Settings } from "../config/settings";
import { layerfsJson } from "../layerfs/client";
import { mirrorHostTree } from "../layerfs/sync";
import { releaseLayerfsIdentity } from "../layerfs/recovery";
import { type LayerfsRecord, readLayerfsRecords, writeLayerfsRecord } from "../layerfs/records";
import { resolveLayerfsProject } from "../layerfs/projects";
import { checkoutStem } from "../ovnfs/checkouts";
import { cfgLayerfsKeepBranches } from "../task/settings";
import type { SessionWorktree, WorktreeBackend } from "./backend";
import { resolveAvailableWorktreePath } from "./paths";

const HOST_MACHINE = process.platform === "darwin" ? "macos-host" : "linux-host";

function sessionLayerBranch(branch: string, sourceRoot: string): string {
	const stem = checkoutStem(branch, 42) || "wt";
	return `omp-wt-${stem}-${hashPath(sourceRoot)}`;
}

async function mountIsLive(root: string): Promise<boolean> {
	try {
		const stat = await fs.stat(path.join(root, ".git"));
		return stat.isDirectory() || stat.isFile();
	} catch {
		return false;
	}
}

async function removeRecorded(record: LayerfsRecord): Promise<void> {
	// `/wt` exit planning and `omp worktree clear` already own the user decision;
	// moved commits are pushed by the caller before this teardown runs.
	await releaseLayerfsIdentity(record, { force: true, discard: true });
	await fs.rmdir(record.root).catch(() => {});
}

/** Session `/wt` backend. Creation uses settings; inventory/removal use each record's command. */
export function layerfsWorktree(settings?: Settings): WorktreeBackend {
	return {
		async create(start) {
			if (!settings) throw new Error("LayerFS worktree creation requires settings");
			if (process.platform === "win32") {
				throw new Error("LayerFS host worktrees are supported on Linux and macOS; on Windows run OMP in WSL2.");
			}
			const source = start.repository.info().repoRoot;
			const { runtime, project } = await resolveLayerfsProject(settings, source, {
				caller: `ompx_wt_${process.pid}`,
			});
			const layerBranch = sessionLayerBranch(start.branch, source);
			const slug = `${checkoutStem(start.branch, 48) || "wt"}-${hashPath(source)}`;
			const basePath = getWorktreeDir(slug);
			const root = await resolveAvailableWorktreePath(basePath, await start.repository.worktrees());
			await fs.mkdir(root, { recursive: true });
			const workspace = `host:${layerBranch}`;
			const keepBranch = cfgLayerfsKeepBranches.get(settings);
			const record: LayerfsRecord = {
				...project,
				command: runtime.command,
				layerfsRoot: runtime.root,
				layerBranch,
				workspace,
				created: new Date().toISOString(),
				keepBranch,
				root: await fs.realpath(root),
				source: resolveEquivalentPath(source),
				gitBranch: start.branch,
			};

			try {
				await layerfsJson(runtime, ["machine", "start", HOST_MACHINE]);
				await layerfsJson(runtime, ["branch", "fork", project.ref, layerBranch, "main"]);
				await layerfsJson(runtime, [
					"workspace",
					"mount",
					project.ref,
					layerBranch,
					"--host",
					"--path",
					record.root,
					"--name",
					layerBranch,
				]);
				await mirrorHostTree(source, record.root);
				const sourceCommonDir = start.repository.info().commonDir;
				await vcs.detachGitDir(record.root, sourceCommonDir);
				const mountedRepo = vcs.requireGit(record.root);
				await mountedRepo.configSet("layerfs.workspace", "true");
				if (!start.keptChanges) {
					await mountedRepo.reset("hard", start.baseCommit);
					await mountedRepo.clean({});
				}
				if (!(await mountedRepo.refExists(`refs/heads/${start.branch}`))) {
					await mountedRepo.checkoutNewBranch(start.branch);
				} else {
					await mountedRepo.checkout(start.branch);
				}
				await writeLayerfsRecord(record);
			} catch (error) {
				await layerfsJson(runtime, ["workspace", "unmount", workspace, "--force"]).catch(() => {});
				if (!keepBranch) await layerfsJson(runtime, ["branch", "remove", project.ref, layerBranch]).catch(() => {});
				await fs.rm(root, { recursive: true, force: true });
				throw new Error(
					`LayerFS worktree creation failed: ${error instanceof Error ? error.message : String(error)}`,
				);
			}

			const worktree: SessionWorktree = {
				path: record.root,
				branch: start.branch,
				sourceCwd: start.sourceCwd,
				baseCommit: start.baseCommit,
				keptChanges: start.keptChanges,
				layerfs: record,
			};
			return worktree;
		},

		async inspect(worktree) {
			const identity = worktree.layerfs;
			if (!identity) throw new Error(`Not a LayerFS worktree: ${worktree.path}`);
			const repo = (await mountIsLive(identity.root)) ? vcs.git(identity.root) : null;
			return { checkout: repo, branchRepo: repo, missingBranchRepoMeansMoved: false };
		},

		async remove(worktree, moved) {
			const identity = worktree.layerfs;
			if (!identity) throw new Error(`Not a LayerFS worktree: ${worktree.path}`);
			if (moved) {
				const mountedRepo = vcs.requireGit(worktree.path);
				const ref = `refs/heads/${worktree.branch}`;
				await mountedRepo.push({ remote: identity.source, refspec: `${ref}:${ref}` });
			}
			const record = (await readLayerfsRecords()).find(
				item =>
					item.command === identity.command &&
					item.workspace === identity.workspace &&
					item.layerBranch === identity.layerBranch,
			);
			await removeRecorded(record ?? (identity as LayerfsRecord));
		},

		async managed() {
			const records = await readLayerfsRecords();
			return Promise.all(
				records.map(async record => ({
					path: record.root,
					kind: "layerfs" as const,
					parentRepo: record.source,
					branch: record.gitBranch ?? record.layerBranch,
					orphanReason: (await mountIsLive(record.root)) ? undefined : "LayerFS mount is unavailable",
					remove: () => removeRecorded(record),
				})),
			);
		},

		async locations() {
			const records = await readLayerfsRecords();
			return Promise.all(
				records.map(async record => ({
					root: record.root,
					source: record.source,
					offline: !(await mountIsLive(record.root)),
					removed: false,
				})),
			);
		},
	};
}
