/**
 * LayerFS-backed isolated task workspaces.
 *
 * OMP's main process owns the LayerFS lifecycle. The mounted directory contains
 * the imported repository with its `.git`, so the existing baseline/delta and
 * merge pipeline captures agent changes without a second patch format.
 */
import * as fs from "node:fs/promises";
import * as path from "node:path";
import * as vcs from "@oh-my-pi/pi-natives/vcs";
import { logger } from "@oh-my-pi/pi-utils";
import { layerfsJson } from "../layerfs/client";
import { mirrorHostTree } from "../layerfs/sync";
import { releaseLayerfsCheckout } from "../layerfs/recovery";
import { type LayerfsCheckoutRecord, LAYERFS_CHECKOUT_FILE, parseLayerfsProjectRef } from "../layerfs/records";
import { resolveLayerfsProject } from "../layerfs/projects";
import { checkoutStem } from "../ovnfs/checkouts";
import type { Settings } from "../config/settings";
import type { IsolationWorkspace, OpenWorkspace, RetainedWorkspace } from "./isolation-runner";
import { vacateIsolationSlot } from "./isolation-runner";
import { writeIsolationOwner } from "./isolation-ownership";
import { cfgLayerfsKeepBranches } from "./settings";
import { taskIsolationBaseDir } from "./worktree";

const HOST_MACHINE = process.platform === "darwin" ? "macos-host" : "linux-host";

function taskBranch(agentId: string): string {
	const stem = checkoutStem(agentId, 40) || "task";
	const suffix = Math.floor(Math.random() * 2 ** 24)
		.toString(16)
		.padStart(6, "0");
	return `omp-task-${stem}-${suffix}`;
}

async function claimFreeSlot(baseDir: string): Promise<boolean> {
	try {
		await fs.mkdir(baseDir);
		return true;
	} catch (error) {
		const code = (error as NodeJS.ErrnoException).code;
		if (code === "EEXIST") return false;
		if (code !== "ENOENT") throw error;
	}
	await fs.mkdir(path.dirname(baseDir), { recursive: true });
	return claimFreeSlot(baseDir);
}

class LayerfsTaskWorkspace implements IsolationWorkspace {
	constructor(
		readonly dir: string,
		private baseDir: string,
	) {}

	async retain(): Promise<RetainedWorkspace> {
		const moved = await vacateIsolationSlot(this.baseDir);
		if (!moved) return { dir: this.dir, sidecarOk: true };
		this.baseDir = moved;
		return { dir: path.join(moved, path.basename(this.dir)), sidecarOk: true };
	}

	async cleanup(): Promise<void> {
		try {
			const released = await releaseLayerfsCheckout(this.baseDir, { discard: true });
			if (!released.found) {
				// No verified unmount: the base directory may still contain a live
				// FUSE mount, so recursive deletion could traverse LayerFS files.
				logger.warn("LayerFS cleanup found no sidecar; leaving directory for recovery", {
					dir: this.baseDir,
				});
				return;
			}
			await fs.rm(this.baseDir, { recursive: true, force: true });
		} catch (error) {
			// Keep the sidecar and base directory: `omp worktree clear` owns the
			// retry path, and throwing here would replace the captured task result.
			logger.warn("LayerFS workspace removal failed; `omp worktree clear` retries it", {
				dir: this.baseDir,
				error: error instanceof Error ? error.message : String(error),
			});
		}
	}
}

/** Open one LayerFS host mount for an isolated subagent run. */
export function layerfsWorkspace(settings: Settings, session?: string): OpenWorkspace {
	return async (repoRoot, agentId) => {
		if (process.platform === "win32") {
			throw new Error("LayerFS host isolation is supported on Linux and macOS; on Windows run OMP in WSL2.");
		}
		const caller = session ? `ompx_${session.replace(/[^A-Za-z0-9_-]/g, "_")}` : `ompx_task_${process.pid}`;
		const { runtime, project } = await resolveLayerfsProject(settings, repoRoot, { caller });
		const keepBranch = cfgLayerfsKeepBranches.get(settings);
		const baseDir = taskIsolationBaseDir(repoRoot, agentId);

		if (!(await claimFreeSlot(baseDir))) {
			try {
				await releaseLayerfsCheckout(baseDir, { force: true });
			} catch (error) {
				const message = error instanceof Error ? error.message : String(error);
				const preserved = await vacateIsolationSlot(baseDir);
				if (!preserved) {
					throw new Error(
						`LayerFS isolation failed: could not release the previous workspace (${message}); its record was kept for \`omp worktree clear\`.`,
					);
				}
				logger.warn("moved a stale LayerFS workspace record aside after removal failed", {
					dir: baseDir,
					preserved,
					error: message,
				});
			}
			await fs.rm(baseDir, { recursive: true, force: true });
			await fs.mkdir(baseDir, { recursive: true });
		}

		await writeIsolationOwner(baseDir, agentId);
		const branch = taskBranch(agentId);
		const workspace = `host:${branch}`;
		const mountPath = path.join(baseDir, "m");
		await fs.mkdir(mountPath, { recursive: true });

		const sidecar: LayerfsCheckoutRecord = {
			...parseLayerfsProjectRef(project.ref),
			command: runtime.command,
			layerfsRoot: runtime.root,
			layerBranch: branch,
			workspace,
			created: new Date().toISOString(),
			keepBranch,
			root: mountPath,
			source: repoRoot,
		};
		await Bun.write(path.join(baseDir, LAYERFS_CHECKOUT_FILE), JSON.stringify(sidecar, null, 2));

		try {
			await layerfsJson(runtime, ["machine", "start", HOST_MACHINE]);
			await layerfsJson(runtime, ["branch", "fork", project.ref, branch, "main"]);
			await layerfsJson(runtime, [
				"workspace",
				"mount",
				project.ref,
				branch,
				"--host",
				"--path",
				mountPath,
				"--name",
				branch,
			]);
			await mirrorHostTree(repoRoot, mountPath);
			const sourceCommonDir = vcs.requireGit(repoRoot).info().commonDir;
			await vcs.detachGitDir(mountPath, sourceCommonDir);
			await vcs.requireGit(mountPath).configSet("layerfs.workspace", "true");
		} catch (error) {
			await layerfsJson(runtime, ["workspace", "unmount", workspace, "--force"]).catch(() => {});
			if (!keepBranch) await layerfsJson(runtime, ["branch", "remove", project.ref, branch]).catch(() => {});
			await fs.rm(baseDir, { recursive: true, force: true });
			const message = error instanceof Error ? error.message : String(error);
			throw new Error(
				`LayerFS isolation failed: ${message} (check layerfs CLI/FUSE; set isolation.backend to native or ovnfs to bypass LayerFS)`,
			);
		}

		return new LayerfsTaskWorkspace(mountPath, baseDir);
	};
}
