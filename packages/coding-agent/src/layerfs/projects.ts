/** Resolve the LayerFS Project that backs an OMP repository. */
import * as os from "node:os";
import * as path from "node:path";
import { hashPath, resolveEquivalentPath } from "@oh-my-pi/pi-utils";
import type { Settings } from "../config/settings";
import { checkoutStem } from "../ovnfs/checkouts";
import {
	cfgLayerfsAutoProvision,
	cfgLayerfsProject,
	cfgLayerfsRoot,
	cfgLayerfsStore,
	layerfsCommand,
} from "../task/settings";
import { LayerfsError, layerfsJson, type LayerfsRuntimeOptions } from "./client";
import {
	type LayerfsProjectRef,
	parseLayerfsProjectRef,
	readLayerfsProjectMap,
	writeLayerfsProjectMap,
} from "./records";

export const LAYERFS_HOST_MACHINE = process.platform === "darwin" ? "macos-host" : "linux-host";

export interface ResolveLayerfsProjectOptions {
	/** Create the Store/Project when the managed mapping is absent. */
	provision?: boolean;
	caller?: string;
}

export function layerfsRuntime(settings: Settings, caller?: string): LayerfsRuntimeOptions {
	const command = layerfsCommand(settings);
	if (!command) throw new Error("LayerFS is not available on PATH; set layerfs.path or install the layerfs CLI.");
	const configuredRoot = cfgLayerfsRoot.get(settings)?.trim();
	const root = !configuredRoot
		? undefined
		: configuredRoot === "~"
			? os.homedir()
			: configuredRoot.startsWith("~/")
				? path.join(os.homedir(), configuredRoot.slice(2))
				: configuredRoot;
	return { command, root, caller };
}

async function ensureStore(runtime: LayerfsRuntimeOptions, store: string): Promise<void> {
	try {
		await layerfsJson(runtime, ["store", "create", store]);
	} catch (error) {
		if (error instanceof LayerfsError && (error.code === "Exists" || /exists/i.test(error.message))) return;
		throw error;
	}
}

async function assertHostProject(runtime: LayerfsRuntimeOptions, project: LayerfsProjectRef): Promise<void> {
	let detail: { machine?: string };
	try {
		detail = await layerfsJson<{ machine?: string }>(runtime, ["project", "get", project.ref, "--detail"]);
	} catch (error) {
		if (error instanceof LayerfsError && (error.code === "NotFound" || /not found/i.test(error.message))) {
			throw new Error(`LayerFS project ${project.ref} does not exist; create it with \`layerfs project init\`.`);
		}
		throw error;
	}
	if (detail.machine && detail.machine !== LAYERFS_HOST_MACHINE) {
		throw new Error(
			`LayerFS project ${project.ref} lives on ${detail.machine}, but OMP host mounts require ${LAYERFS_HOST_MACHINE}. Use a host Store/Project; Docker Sandbox-only Workspaces are not an OMP cwd backend.`,
		);
	}
}

function managedProjectRef(repoRoot: string, store: string): LayerfsProjectRef {
	const slug = checkoutStem(path.basename(repoRoot), 28) || "repo";
	const name = `${slug}-${hashPath(repoRoot)}`;
	return parseLayerfsProjectRef(`${store}/${name}`);
}

/**
 * Resolve an explicit `<store>/<project>` setting first, then OMP's managed
 * repo-to-project map. Explicit `isolation.backend=layerfs` may provision the
 * managed Project; `auto` never imports a repository implicitly.
 */
export async function resolveLayerfsProject(
	settings: Settings,
	repoRootInput: string,
	options: ResolveLayerfsProjectOptions = {},
): Promise<{ runtime: LayerfsRuntimeOptions; project: LayerfsProjectRef }> {
	const repoRoot = resolveEquivalentPath(repoRootInput);
	const runtime = layerfsRuntime(settings, options.caller ?? `ompx_${process.pid}`);
	const explicit = cfgLayerfsProject.get(settings)?.trim();
	if (explicit) {
		const project = parseLayerfsProjectRef(explicit);
		await assertHostProject(runtime, project);
		return { runtime, project };
	}

	const map = await readLayerfsProjectMap();
	const mapped = map[repoRoot] ?? map[resolveEquivalentPath(repoRootInput)];
	if (mapped) {
		const project = parseLayerfsProjectRef(mapped);
		await assertHostProject(runtime, project);
		return { runtime, project };
	}

	const provision = options.provision ?? cfgLayerfsAutoProvision.get(settings);
	if (!provision) {
		throw new Error(
			`No LayerFS project is mapped to ${repoRoot}. Set layerfs.project to <store>/<project>, run \`layerfs project init\`, or enable layerfs.autoProvision.`,
		);
	}

	const store = cfgLayerfsStore.get(settings)?.trim() || "ompx";
	const project = managedProjectRef(repoRoot, store);
	await ensureStore(runtime, store);
	try {
		await layerfsJson(runtime, ["project", "init", project.ref, repoRoot]);
	} catch (error) {
		if (!(error instanceof LayerfsError && (error.code === "Exists" || /exists/i.test(error.message)))) throw error;
	}
	map[repoRoot] = project.ref;
	await writeLayerfsProjectMap(map);
	return { runtime, project };
}
