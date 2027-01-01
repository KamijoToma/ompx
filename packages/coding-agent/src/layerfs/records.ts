/** Persistent provenance for LayerFS workspaces OMP owns. */
import * as fs from "node:fs/promises";
import * as path from "node:path";
import { getWorktreesDir, isEnoent, isRecord } from "@oh-my-pi/pi-utils";
import type { LayerfsRuntimeOptions } from "./client";

export const LAYERFS_RECORD_DIR = ".layerfs";
export const LAYERFS_CHECKOUT_FILE = ".omp-layerfs.json";
export const LAYERFS_PROJECT_MAP_FILE = "projects.json";

export interface LayerfsProjectRef {
	store: string;
	project: string;
	/** Full `<store>/<project>` reference accepted by the CLI. */
	ref: string;
}

export interface LayerfsIdentity extends LayerfsProjectRef {
	command: string;
	/** LayerFS home (`LAYERFS_ROOT`); absent means the CLI default. */
	layerfsRoot?: string;
	/** LayerFS Branch backing the mount. */
	layerBranch: string;
	/** Workspace handle, `<sandbox>:<name>`. */
	workspace: string;
	created: string;
	/** Keep the LayerFS Branch after unmount; session records default to true. */
	keepBranch?: boolean;
}

export interface LayerfsWorkspaceIdentity extends LayerfsIdentity {
	/** Host mount directory OMP passes to child processes. */
	root: string;
	/** Source repository root. */
	source: string;
	/** Git branch checked out inside the mounted repository for `/wt`. */
	gitBranch?: string;
}

export interface LayerfsRecord extends LayerfsWorkspaceIdentity {
	removed?: boolean;
}

/** Sidecar stored in a task-isolation base directory for crash recovery. */
export type LayerfsCheckoutRecord = LayerfsIdentity & {
	root?: string;
	source?: string;
	gitBranch?: string;
};

function recordFile(record: LayerfsRecord): string {
	const key = Bun.hash(
		JSON.stringify([record.command, record.ref, record.layerBranch, record.workspace, record.created]),
	).toString(16);
	return path.join(getWorktreesDir(), LAYERFS_RECORD_DIR, `${key}.json`);
}

export async function writeLayerfsRecord(record: LayerfsRecord): Promise<void> {
	const target = recordFile(record);
	const temp = `${target}.${crypto.randomUUID()}.tmp`;
	try {
		await fs.mkdir(path.dirname(target), { recursive: true });
		await Bun.write(temp, JSON.stringify(record));
		await fs.rename(temp, target);
	} finally {
		await fs.rm(temp, { force: true });
	}
}

function validateRecord(value: unknown, file: string): LayerfsRecord {
	const required = [
		"command",
		"store",
		"project",
		"ref",
		"layerBranch",
		"workspace",
		"root",
		"source",
		"created",
	] as const;
	if (!isRecord(value) || required.some(key => typeof value[key] !== "string")) {
		throw new Error(`Invalid LayerFS worktree record: ${file}`);
	}
	const record = value as unknown as LayerfsRecord;
	if (!path.isAbsolute(record.root) || !path.isAbsolute(record.source)) {
		throw new Error(`Invalid LayerFS worktree record paths: ${file}`);
	}
	return { ...record, removed: value.removed === true, keepBranch: value.keepBranch === true };
}

export async function readLayerfsRecords(): Promise<LayerfsRecord[]> {
	const dir = path.join(getWorktreesDir(), LAYERFS_RECORD_DIR);
	let names: string[];
	try {
		names = await fs.readdir(dir);
	} catch (error) {
		if (isEnoent(error)) return [];
		throw error;
	}
	const records = await Promise.all(
		names
			.filter(name => name.endsWith(".json") && name !== LAYERFS_PROJECT_MAP_FILE)
			.map(async name => validateRecord(await Bun.file(path.join(dir, name)).json(), path.join(dir, name))),
	);
	return records.sort((a, b) => a.created.localeCompare(b.created));
}

export async function removeLayerfsRecordFile(record: LayerfsRecord): Promise<void> {
	await fs.rm(recordFile(record), { force: true });
}

export async function readLayerfsCheckout(dir: string): Promise<LayerfsCheckoutRecord | undefined> {
	try {
		const value: unknown = await Bun.file(path.join(dir, LAYERFS_CHECKOUT_FILE)).json();
		if (!isRecord(value)) return undefined;
		const required = ["command", "store", "project", "ref", "layerBranch", "workspace", "created"] as const;
		if (required.some(key => typeof value[key] !== "string")) {
			throw new Error(`Invalid LayerFS isolation record in ${dir}`);
		}
		return value as unknown as LayerfsCheckoutRecord;
	} catch (error) {
		if (isEnoent(error)) return undefined;
		throw error;
	}
}

export function runtimeForLayerfsRecord(
	record: Pick<LayerfsIdentity, "command" | "layerfsRoot">,
	caller = `ompx_${process.pid}`,
): LayerfsRuntimeOptions {
	return { command: record.command, root: record.layerfsRoot, caller };
}

export function parseLayerfsProjectRef(ref: string): LayerfsProjectRef {
	const slash = ref.indexOf("/");
	if (slash <= 0 || slash === ref.length - 1 || ref.includes("/", slash + 1)) {
		throw new Error(`LayerFS project must be <store>/<project>, got ${ref}`);
	}
	return { store: ref.slice(0, slash), project: ref.slice(slash + 1), ref };
}

export function layerfsProjectMapFile(): string {
	return path.join(getWorktreesDir(), LAYERFS_RECORD_DIR, LAYERFS_PROJECT_MAP_FILE);
}

export async function readLayerfsProjectMap(): Promise<Record<string, string>> {
	try {
		const value: unknown = await Bun.file(layerfsProjectMapFile()).json();
		return isRecord(value) ? (value as Record<string, string>) : {};
	} catch (error) {
		if (isEnoent(error)) return {};
		throw error;
	}
}

export async function writeLayerfsProjectMap(map: Record<string, string>): Promise<void> {
	const file = layerfsProjectMapFile();
	await fs.mkdir(path.dirname(file), { recursive: true });
	const temp = `${file}.${crypto.randomUUID()}.tmp`;
	try {
		await Bun.write(temp, JSON.stringify(map, null, 2));
		await fs.rename(temp, file);
	} finally {
		await fs.rm(temp, { force: true });
	}
}
