/**
 * Process boundary for the LayerFS CLI.
 *
 * The OMP main process calls this module directly. Bash tool children run under
 * the shell's file-change seccomp filter with `PR_SET_NO_NEW_PRIVS`, which makes
 * the setuid `fusermount3` helper fail; mounting therefore must never be proxied
 * through a Bash tool command.
 */
import { isRecord } from "@oh-my-pi/pi-utils";

export interface LayerfsRuntimeOptions {
	command: string;
	/** LayerFS root (`LAYERFS_ROOT`), with `~` expanded by the settings resolver. */
	root?: string;
	caller?: string;
}

export class LayerfsError extends Error {
	constructor(
		readonly code: string | number,
		message: string,
		readonly fix?: string,
	) {
		super(fix ? `${message}\nFix: ${fix}` : message);
		this.name = "LayerfsError";
	}
}

function childEnvironment(options: LayerfsRuntimeOptions): Record<string, string> {
	const env: Record<string, string> = {};
	for (const [key, value] of Object.entries(process.env)) {
		if (value !== undefined) env[key] = value;
	}
	env.LAYERFS_CALLER = options.caller?.trim() || `ompx_${process.pid}`;
	if (options.root) env.LAYERFS_ROOT = options.root;
	return env;
}

interface LayerfsProcessResult {
	exitCode: number;
	stdout: string;
	stderr: string;
}

/** Run a host executable without LayerFS's `--json` framing. */
export async function runHostProcess(
	command: string,
	args: readonly string[],
	options: { cwd?: string; env?: Record<string, string>; signal?: AbortSignal } = {},
): Promise<LayerfsProcessResult> {
	const proc = Bun.spawn({
		cmd: [command, ...args],
		cwd: options.cwd,
		env: options.env,
		stdout: "pipe",
		stderr: "pipe",
		signal: options.signal,
		windowsHide: true,
	});
	const [stdout, stderr, exitCode] = await Promise.all([
		new Response(proc.stdout).text(),
		new Response(proc.stderr).text(),
		proc.exited,
	]);
	return { exitCode, stdout, stderr };
}

function parseJsonLine(stdout: string): unknown {
	const line = stdout
		.split(/\r?\n/)
		.map(value => value.trim())
		.filter(Boolean)
		.at(-1);
	if (!line) return undefined;
	try {
		return JSON.parse(line) as unknown;
	} catch {
		return undefined;
	}
}

/** Run a LayerFS JSON call and parse its one-line answer. */
export async function layerfsJson<T extends object>(
	runtime: LayerfsRuntimeOptions,
	args: readonly string[],
	signal?: AbortSignal,
): Promise<T> {
	const result = await runHostProcess(runtime.command, [...args, "--json"], {
		env: childEnvironment(runtime),
		signal,
	});
	const parsed = parseJsonLine(result.stdout);
	if (result.exitCode === 0 && isRecord(parsed)) return parsed as T;
	if (isRecord(parsed)) {
		throw new LayerfsError(
			typeof parsed.error === "string" ? parsed.error : result.exitCode,
			typeof parsed.message === "string" ? parsed.message : `layerfs exited with status ${result.exitCode}`,
			typeof parsed.fix === "string" ? parsed.fix : undefined,
		);
	}
	const detail = result.stderr.trim() || result.stdout.trim() || `layerfs exited with status ${result.exitCode}`;
	throw new LayerfsError(result.exitCode, detail);
}
