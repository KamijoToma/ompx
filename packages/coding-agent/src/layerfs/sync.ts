/** Mirror the live host checkout into a freshly mounted LayerFS Workspace. */
import { runHostProcess } from "./client";

/**
 * LayerFS Project import is a point-in-time copy. Task and `/wt` creation must
 * start from the current working tree (including uncommitted and ignored files,
 * matching OMP's local isolation contract), so rsync replaces the imported tree
 * after the host mount is attached. The mounted `.git` then remains an ordinary
 * Git repository and OMP's existing baseline/delta/merge pipeline works unchanged.
 */
export async function mirrorHostTree(source: string, mountPath: string): Promise<void> {
	const result = await runHostProcess("rsync", [
		"-a",
		"--delete",
		`${source.replace(/\/+$/, "")}/`,
		`${mountPath.replace(/\/+$/, "")}/`,
	]);
	if (result.exitCode !== 0) {
		throw new Error(
			`rsync into LayerFS mount failed (${result.exitCode}): ${result.stderr.trim() || result.stdout.trim()}`,
		);
	}
}
