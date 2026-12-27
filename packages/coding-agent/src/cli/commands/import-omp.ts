import * as fs from "node:fs/promises";
import * as os from "node:os";
import * as path from "node:path";
import { getAgentDir, isEnoent, isRecord, MAIN_CONFIG_FILENAMES, pathIsWithin } from "@oh-my-pi/pi-utils";
import { stringifyYamlConfig } from "@oh-my-pi/pi-utils/yaml-config";
import { cfgDefaultThinkingLevel } from "../../session/settings";
import { YAML } from "bun";

/** Only copy identifiers and display preferences. Never load the source as a Settings instance. */
function preferences(source: unknown): Record<string, unknown> {
	if (!isRecord(source)) throw new Error("Expected a mapping in the OMP configuration");
	const result: Record<string, unknown> = {};
	const { theme, modelRoles, hideThinkingBlock, defaultThinkingLevel } = source;
	if (typeof hideThinkingBlock === "boolean") result.hideThinkingBlock = hideThinkingBlock;
	if (cfgDefaultThinkingLevel.enumValues?.some(level => level === defaultThinkingLevel)) {
		result.defaultThinkingLevel = defaultThinkingLevel;
	}
	if (isRecord(theme)) {
		const slots = Object.entries(theme).filter(
			([key, value]) => (key === "light" || key === "dark") && typeof value === "string" && /^[\w-]+$/.test(value),
		);
		if (slots.length) result.theme = Object.fromEntries(slots);
	}
	if (isRecord(modelRoles)) {
		const roles = Object.entries(modelRoles).filter(
			([role, model]) =>
				/^[a-z][\w-]*$/i.test(role) &&
				role !== "constructor" &&
				typeof model === "string" &&
				/^[\w-][\w.-]*(?:\/[\w-][\w.-]*)*$/.test(model),
		);
		if (roles.length) result.modelRoles = Object.fromEntries(roles);
	}
	return result;
}

async function existingConfig(dir: string): Promise<string | undefined> {
	for (const name of MAIN_CONFIG_FILENAMES) {
		const file = path.join(dir, name);
		try {
			if (!(await fs.lstat(file)).isFile()) throw new Error(`Expected a regular file at ${file}`);
			return file;
		} catch (error) {
			if (!isEnoent(error)) throw error;
		}
	}
}

/** Explicit one-way import from the default upstream profile into an unconfigured OMP-X profile. */
export async function importOmpConfig(): Promise<{ path: string; keys: string[] }> {
	const upstream = path.join(os.homedir(), ".omp");
	const dir = getAgentDir();
	if (pathIsWithin(upstream, dir, { throughMissing: true })) throw new Error("Refusing to write inside ~/.omp");
	const existing = await existingConfig(dir);
	if (existing) throw new Error(`Refusing to overwrite ${existing}`);
	const source = await existingConfig(path.join(upstream, "agent"));
	if (!source) throw new Error("No OMP configuration found in ~/.omp/agent");
	const config = preferences(YAML.parse(await fs.readFile(source, "utf8")));
	const keys = Object.keys(config);
	if (!keys.length) throw new Error("No supported preferences found in the OMP configuration");
	const target = path.join(dir, MAIN_CONFIG_FILENAMES[0]);
	await fs.mkdir(dir, { recursive: true, mode: 0o700 });
	await fs.writeFile(target, stringifyYamlConfig(config), { flag: "wx", mode: 0o600 });
	return { path: target, keys };
}
