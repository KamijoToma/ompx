import { afterEach, beforeEach, describe, expect, it } from "bun:test";
import * as fs from "node:fs/promises";
import * as os from "node:os";
import * as path from "node:path";
import * as vcs from "@oh-my-pi/pi-natives/vcs";
import { setWorktreesDir } from "@oh-my-pi/pi-utils";
import { Settings } from "../../src/config/settings";
import { releaseLayerfsCheckout } from "../../src/layerfs/recovery";
import { readLayerfsRecords } from "../../src/layerfs/records";
import { layerfsWorkspace } from "../../src/task/layerfs";
import { layerfsWorktree } from "../../src/worktree/layerfs";

const FAKE_COMMIT = "0123456789abcdef0123456789abcdef01234567";

async function makeRepo(root: string): Promise<string> {
	const repo = path.join(root, "repo");
	await fs.mkdir(repo, { recursive: true });
	const run = (args: string[]) => {
		const result = Bun.spawnSync({ cmd: ["git", ...args], cwd: repo, stdout: "pipe", stderr: "pipe" });
		if (result.exitCode !== 0) throw new Error(result.stderr.toString());
	};
	run(["init", "-q", "-b", "main"]);
	run(["config", "user.email", "layerfs-test@example.com"]);
	run(["config", "user.name", "LayerFS Test"]);
	await Bun.write(path.join(repo, "README.md"), "# LayerFS test repo\n");
	run(["add", "."]);
	run(["commit", "-qm", "init"]);
	return repo;
}

describe("LayerFS isolation backend", () => {
	let root: string;
	let worktreeRoot: string;
	let command: string;
	let logFile: string;
	let savedWorktreeDir: string | undefined;

	beforeEach(async () => {
		root = await fs.mkdtemp(path.join(os.tmpdir(), "ompx-layerfs-test-"));
		worktreeRoot = path.join(root, "wt");
		await fs.mkdir(worktreeRoot, { recursive: true });
		savedWorktreeDir = process.env.OMP_WORKTREE_DIR;
		process.env.OMP_WORKTREE_DIR = worktreeRoot;
		setWorktreesDir(worktreeRoot);
		logFile = path.join(root, "layerfs.calls.log");
		command = path.join(root, "layerfs");
		const script = `#!/usr/bin/env bash
set -euo pipefail
printf '%s\\n' "$*" >> ${JSON.stringify(logFile)}
if [[ "\${LAYERFS_TEST_CHANGES:-0}" == 1 && "$*" == *"workspace status"* ]]; then
  printf '%s\\n' '{"changes":[{"path":"/changed.txt","change":"added"}]}'
elif [[ "$*" == *"project get"* ]]; then
  printf '%s\\n' '{"project":"ompx/test","state":"ready"}'
elif [[ "$*" == *"branch fork"* ]]; then
  printf '%s\\n' '{"commit":"${FAKE_COMMIT}"}'
elif [[ "$*" == *"workspace mount"* ]]; then
  printf '%s\\n' '{"workspace":"host:test","path":""}'
elif [[ "$*" == *"workspace status"* ]]; then
  printf '%s\\n' '{"changes":[]}'
elif [[ "$*" == *"workspace unmount"* && "\${LAYERFS_FAIL_UNMOUNT:-0}" == 1 ]]; then
  printf '%s\\n' '{"error":"Busy","message":"mount is busy"}'
  exit 125
else
  printf '%s\\n' '{"ok":true,"commit":"${FAKE_COMMIT}"}'
fi
`;
		await Bun.write(command, script);
		await fs.chmod(command, 0o755);
	});

	afterEach(async () => {
		setWorktreesDir(undefined);
		if (savedWorktreeDir === undefined) delete process.env.OMP_WORKTREE_DIR;
		else process.env.OMP_WORKTREE_DIR = savedWorktreeDir;
		await fs.rm(root, { recursive: true, force: true });
	});

	function settings() {
		return Settings.isolated({
			"layerfs.path": command,
			"layerfs.project": "ompx/test",
			"layerfs.autoProvision": false,
			"layerfs.keepBranches": false,
		});
	}

	it("mounts a mirrored task workspace and removes its Branch on cleanup", async () => {
		const repo = await makeRepo(root);
		const workspace = await layerfsWorkspace(settings(), "session-1")(repo, "agent-1");
		const calls = await Bun.file(logFile).text();

		expect(workspace.dir).toMatch(/\/t[0-9a-f]+\/m$/);
		expect(await Bun.file(path.join(workspace.dir, "README.md")).text()).toContain("LayerFS test repo");
		const sidecar = JSON.parse(
			await Bun.file(path.join(path.dirname(workspace.dir), ".omp-layerfs.json")).text(),
		) as Record<string, string>;
		expect(sidecar.ref).toBe("ompx/test");
		expect(sidecar.workspace).toMatch(/^host:omp-task-/);
		expect(calls).toContain("workspace mount");
		expect(calls).toContain("--host");
		expect(calls).toContain("--path");

		await Bun.write(path.join(workspace.dir, "agent.txt"), "change\n");
		await workspace.cleanup();

		const after = await Bun.file(logFile).text();
		expect(after).toContain("workspace unmount");
		expect(after).toContain("--discard");
		expect(after).toContain("branch remove");
		await expect(fs.stat(path.dirname(workspace.dir))).rejects.toMatchObject({ code: "ENOENT" });
	});

	it("creates, lists, inspects and removes a session LayerFS worktree", async () => {
		const repo = await makeRepo(root);
		const repository = vcs.requireGit(repo);
		const baseCommit = await repository.headSha();
		if (!baseCommit) throw new Error("missing base commit");
		const backend = layerfsWorktree(settings());
		const worktree = await backend.create({
			repository,
			settings: settings(),
			branch: "wt/layerfs-test",
			sourceCwd: repo,
			baseCommit,
			keptChanges: true,
		});

		expect(worktree.layerfs?.workspace).toMatch(/^host:omp-wt-/);
		expect(await Bun.file(path.join(worktree.path, "README.md")).text()).toContain("LayerFS test repo");
		const inspection = await backend.inspect(worktree);
		expect(inspection.checkout).not.toBeNull();
		const managed = await backend.managed();
		expect(managed).toHaveLength(1);
		expect(managed[0]).toMatchObject({ kind: "layerfs", path: worktree.path });

		await backend.remove(worktree, false);
		const records = await readLayerfsRecords();
		expect(records).toHaveLength(0);
		const calls = await Bun.file(logFile).text();
		expect(calls).toContain("workspace unmount");
		expect(calls).toContain("branch remove");
		// The fake CLI does not turn the mountpoint into an empty directory; the
		// real unmount does, and removeRecorded's rmdir then removes it.
		await fs.rm(worktree.path, { recursive: true, force: true });
	});

	it("keeps a failed unmount sidecar for worktree clear recovery", async () => {
		const baseDir = path.join(worktreeRoot, "tdeadbeef");
		await fs.mkdir(baseDir, { recursive: true });
		await Bun.write(
			path.join(baseDir, ".omp-layerfs.json"),
			JSON.stringify({
				command,
				store: "ompx",
				project: "test",
				ref: "ompx/test",
				layerBranch: "omp-task-dead",
				workspace: "host:omp-task-dead",
				created: new Date().toISOString(),
				keepBranch: false,
			}),
		);
		process.env.LAYERFS_FAIL_UNMOUNT = "1";
		await expect(releaseLayerfsCheckout(baseDir, { force: true, discard: true })).rejects.toThrow(/busy/i);
		delete process.env.LAYERFS_FAIL_UNMOUNT;
		expect(await Bun.file(path.join(baseDir, ".omp-layerfs.json")).exists()).toBe(true);

		const result = await releaseLayerfsCheckout(baseDir, { force: true, discard: true });
		expect(result).toMatchObject({ found: true, preserved: false });
	});
});
