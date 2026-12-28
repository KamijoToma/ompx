import * as fs from "node:fs";
import * as path from "node:path";
import { getAgentDir, isCompiledBinary, isEnoent } from "@oh-my-pi/pi-utils";
import { writeFileAtomicallySync } from "../utils/atomic-file";

export type OmpxChannel = "nightly" | "stable";

// A promoted build has identical bytes on both channels. Keep the choice with
// the installation, independent of shared config.yml, profiles and the cwd.
function channelFile(agentDir: string): string {
	return isCompiledBinary() ? `${process.execPath}.channel` : path.join(agentDir, "ompx.channel");
}

export function readOmpxChannel(agentDir = getAgentDir()): OmpxChannel | undefined {
	const file = channelFile(agentDir);
	try {
		const value = fs.readFileSync(file, "utf8").trim();
		if (value === "stable" || value === "nightly") return value;
		throw new Error(`Invalid OMPX update channel in ${file}. Expected stable or nightly.`);
	} catch (error) {
		if (isEnoent(error)) return undefined;
		throw error;
	}
}

export function saveOmpxChannel(value: OmpxChannel | undefined, agentDir = getAgentDir()): void {
	const file = channelFile(agentDir);
	if (value === undefined) fs.rmSync(file, { force: true });
	else writeFileAtomicallySync(file, `${value}\n`, 0o644);
}
