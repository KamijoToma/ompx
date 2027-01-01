/** Crash-safe LayerFS Workspace teardown used by task cleanup and `omp worktree clear`. */
import { LayerfsError, layerfsJson, type LayerfsRuntimeOptions } from "./client";
import {
	type LayerfsCheckoutRecord,
	type LayerfsRecord,
	readLayerfsCheckout,
	removeLayerfsRecordFile,
	runtimeForLayerfsRecord,
} from "./records";

async function unmountWorkspace(
	runtime: LayerfsRuntimeOptions,
	workspace: string,
	options: { force?: boolean; discard?: boolean } = {},
): Promise<void> {
	const args = ["workspace", "unmount", workspace];
	if (options.discard) args.push("--discard");
	if (options.force) args.push("--force");
	try {
		await layerfsJson(runtime, args);
	} catch (error) {
		if (error instanceof LayerfsError && /not ?found|no workspace|nothing mounted/i.test(error.message)) return;
		throw error;
	}
}

async function removeBranch(runtime: LayerfsRuntimeOptions, project: string, branch: string): Promise<void> {
	try {
		await layerfsJson(runtime, ["branch", "remove", project, branch]);
	} catch (error) {
		if (error instanceof LayerfsError && /not ?found|removed|taken/i.test(error.message)) return;
		throw error;
	}
}

async function hasUncommittedChanges(runtime: LayerfsRuntimeOptions, workspace: string): Promise<boolean> {
	try {
		const status = await layerfsJson<{ changes?: unknown[] }>(runtime, ["workspace", "status", workspace]);
		return Array.isArray(status.changes) && status.changes.length > 0;
	} catch {
		// A missing/stopped workspace has no overlay left to commit.
		return false;
	}
}

export interface ReleaseLayerfsOptions {
	force?: boolean;
	/** Drop uncommitted overlay changes after OMP has captured/applied the Git delta. */
	discard?: boolean;
	/** Commit retained work to its LayerFS Branch before unmount (clear/recovery path). */
	preserveChanges?: boolean;
}

export async function releaseLayerfsIdentity(
	identity: LayerfsCheckoutRecord | LayerfsRecord,
	options: ReleaseLayerfsOptions = {},
): Promise<{ preserved: boolean }> {
	const runtime = runtimeForLayerfsRecord(identity);
	let preserved = false;

	if (!options.discard && options.preserveChanges && (await hasUncommittedChanges(runtime, identity.workspace))) {
		await layerfsJson(runtime, ["workspace", "commit", identity.workspace, "-m", "OMP retained isolated workspace"]);
		preserved = true;
	}

	await unmountWorkspace(runtime, identity.workspace, { force: options.force, discard: options.discard });
	if (identity.keepBranch === false && !preserved) {
		await removeBranch(runtime, identity.ref, identity.layerBranch);
	}
	if ("root" in identity && identity.root && !preserved) {
		await removeLayerfsRecordFile(identity as LayerfsRecord).catch(() => {});
	}
	return { preserved };
}

/**
 * Release the LayerFS Workspace recorded in a task-isolation or retained base
 * directory. The default recovery path commits and keeps the Branch; normal
 * post-capture task cleanup passes `discard: true` because OMP already owns the
 * Git delta. A busy or failed unmount throws so the caller keeps the directory.
 */
export async function releaseLayerfsCheckout(
	dir: string,
	options: ReleaseLayerfsOptions = {},
): Promise<{ found: boolean; preserved: boolean }> {
	const record = await readLayerfsCheckout(dir);
	if (!record) return { found: false, preserved: false };
	const result = await releaseLayerfsIdentity(record, { preserveChanges: true, ...options });
	return { found: true, preserved: result.preserved };
}
