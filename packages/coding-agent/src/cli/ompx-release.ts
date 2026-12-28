import { verify } from "node:crypto";
import * as fs from "node:fs";
import { Transform } from "node:stream";
import { pipeline } from "node:stream/promises";
import { isRecord } from "@oh-my-pi/pi-utils";
import { BUILD_DOWNLOAD_TIMEOUT_MS } from "./build-service";
import { type OmpxChannel, readOmpxChannel } from "./ompx-channel";
import publicKey from "./ompx-release.pem" with { type: "text" };
import type { UpdateProgressListener } from "./update-cli";

const releases = "https://github.com/KamijoToma/ompx/releases/download";

export interface OmpxRelease {
	version: string;
	url: string;
	sha256: string;
}

async function fetchAsset(url: string, signal: AbortSignal): Promise<Response> {
	const token = process.env.OMPX_RELEASE_TOKEN?.trim();
	if (!token) return fetch(url, { signal, cache: "no-store" });
	if (!url.startsWith(`${releases}/`)) throw new Error("Unexpected OMPX release origin");
	const [tag, file] = url.slice(releases.length + 1).split("/");
	const api = "https://api.github.com/repos/KamijoToma/ompx/releases";
	const headers = { Authorization: `Bearer ${token}` };
	const info = await fetch(`${api}/tags/${encodeURIComponent(tag)}`, { headers, signal, redirect: "error" });
	if (info.status === 404 && tag === "channel-stable") return info;
	if (!info.ok) throw new Error(`Cannot read OMPX release ${tag}: HTTP ${info.status}`);
	const release: unknown = await info.json();
	const asset: unknown =
		isRecord(release) && Array.isArray(release.assets)
			? release.assets.find((entry: unknown) => isRecord(entry) && entry.name === file)
			: undefined;
	if (!isRecord(asset) || !Number.isSafeInteger(asset.id)) throw new Error(`Missing OMPX asset ${file}`);
	const response = await fetch(`${api}/assets/${asset.id}`, {
		headers: { ...headers, Accept: "application/octet-stream" },
		signal,
		redirect: "manual",
	});
	if (response.status !== 302) return response;
	const location = new URL(response.headers.get("location") ?? "");
	if (location.protocol !== "https:" || !location.hostname.endsWith(".githubusercontent.com")) {
		throw new Error("Unexpected GitHub asset redirect");
	}
	return fetch(location, { signal, redirect: "error" });
}

async function metadata(url: string, signal: AbortSignal): Promise<Uint8Array> {
	const response = await fetchAsset(url, signal);
	if (response.status === 404 && url.startsWith(`${releases}/channel-stable/`)) {
		throw new Error("OMPX Stable is not available yet. Use 'ompx update --nightly' or try Stable again later.");
	}
	if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
	return new Uint8Array(await response.arrayBuffer());
}

export async function fetchOmpxRelease(
	channel: OmpxChannel = readOmpxChannel() ?? "nightly",
	timeoutMs = 15_000,
): Promise<OmpxRelease> {
	const base = `${releases}/channel-${channel}/index`;
	const signal = AbortSignal.timeout(timeoutMs);
	const [bytes, signature] = await Promise.all([metadata(`${base}.json`, signal), metadata(`${base}.sig`, signal)]);
	return verifyOmpxRelease(bytes, signature, channel, publicKey);
}

export function verifyOmpxRelease(
	bytes: Uint8Array,
	signature: Uint8Array,
	channel: "nightly" | "stable",
	key: string,
): OmpxRelease {
	if (!verify("RSA-SHA256", bytes, key, signature)) throw new Error("Invalid OMPX release signature");
	const index: unknown = JSON.parse(new TextDecoder().decode(bytes));
	if (
		!isRecord(index) ||
		index.product !== "ompx" ||
		index.channel !== channel ||
		typeof index.version !== "string" ||
		!/^\d{4}\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)$/.test(index.version) ||
		!isRecord(index.assets)
	) {
		throw new Error(`Invalid OMPX ${channel} release index`);
	}
	const host = `${process.platform}-${process.arch}`;
	const asset = index.assets[host];
	if (
		!isRecord(asset) ||
		typeof asset.file !== "string" ||
		!/^ompx-[\w.-]+$/.test(asset.file) ||
		typeof asset.sha256 !== "string" ||
		!/^[a-f0-9]{64}$/i.test(asset.sha256)
	) {
		throw new Error(`No valid OMPX release asset for ${host}`);
	}
	return {
		version: index.version,
		url: `${releases}/v${index.version}/${asset.file}`,
		sha256: asset.sha256.toLowerCase(),
	};
}

/** The caller owns the unique staging path and removes it on failure. */
export async function downloadOmpxRelease(
	release: OmpxRelease,
	target: string,
	onProgress?: UpdateProgressListener,
): Promise<void> {
	const response = await fetchAsset(release.url, AbortSignal.timeout(BUILD_DOWNLOAD_TIMEOUT_MS));
	if (!response.ok || !response.body) throw new Error(`${release.url}: HTTP ${response.status}`);
	const total = Number(response.headers.get("content-length"));
	const hash = new Bun.SHA256();
	let received = 0;
	const verifier = new Transform({
		transform(chunk, _encoding, callback) {
			hash.update(chunk);
			received += chunk.byteLength;
			if (total > 0) onProgress?.({ phase: "downloading", version: release.version, received, total });
			callback(null, chunk);
		},
	});
	await pipeline(response.body, verifier, fs.createWriteStream(target, { flags: "wx", mode: 0o600 }));
	if (hash.digest("hex") !== release.sha256) throw new Error("OMPX download SHA-256 mismatch");
	await fs.promises.chmod(target, 0o755);
}
