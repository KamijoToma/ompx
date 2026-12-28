import { afterEach, describe, expect, it, vi } from "bun:test";
import { generateKeyPairSync, sign } from "node:crypto";
import * as fs from "node:fs/promises";
import * as os from "node:os";
import * as path from "node:path";
import { removeWithRetries, setAgentDir, setProjectDir, VERSION } from "@oh-my-pi/pi-utils";
import { downloadOmpxRelease, fetchOmpxRelease, verifyOmpxRelease } from "../../src/cli/ompx-release";
import { Settings } from "../../src/config/settings";
import { cfgUpdateChannel } from "../../src/modes/settings";
import { fixedNpmRegistry } from "../../src/cli/npm-registry";
import { getLatestRelease, installOmpxBinary, runUpdateCommand } from "../../src/cli/update-cli";
import { AgentStorage } from "../../src/session/agent-storage";
import { asGlobalFetch } from "../helpers/fetch-mock";
import { beginSettingsTest, restoreSettingsTestState } from "../helpers/settings-test-state";

const npmjs = fixedNpmRegistry();
const NOT_FOUND = () => new Response(null, { status: 404, statusText: "Not Found" });

interface RecordedRequest {
	url: string;
	authorization: string | null;
	signal?: AbortSignal | null;
}

/** Routes global fetch through `respond`, recording each request. */
function stubFetch(respond: (url: string) => Response | Promise<Response>): RecordedRequest[] {
	const requests: RecordedRequest[] = [];
	vi.spyOn(globalThis, "fetch").mockImplementation(
		asGlobalFetch((input, init) => {
			const url = String(input);
			requests.push({ url, authorization: new Headers(init?.headers).get("authorization"), signal: init?.signal });
			return respond(url);
		}),
	);
	return requests;
}

const urlsOf = (requests: RecordedRequest[]) => requests.map(request => request.url);

afterEach(() => {
	vi.restoreAllMocks();
});

describe("OMP-X standalone releases", () => {
	const base = "https://github.com/KamijoToma/ompx/releases/download";
	const version = "2026.1227.1";
	const host = `${process.platform}-${process.arch}`;
	const file = `ompx-${host}`;
	const url = `${base}/v${version}/${file}`;
	const next = `#!/bin/sh\necho ompx/${version}\n`;
	const sha256 = Bun.SHA256.hash(next, "hex");

	it("keeps private release credentials on the API host when GitHub redirects the download", async () => {
		const before = process.env.OMPX_RELEASE_TOKEN;
		const dir = await fs.mkdtemp(path.join(os.tmpdir(), "ompx-private-"));
		try {
			process.env.OMPX_RELEASE_TOKEN = "test-readonly";
			const storage = "https://release-assets.githubusercontent.com/binary";
			const api = "https://api.github.com/repos/KamijoToma/ompx/releases";
			const requests = stubFetch(location => {
				if (location === `${api}/tags/v${version}`) return Response.json({ assets: [{ name: file, id: 42 }] });
				if (location === `${api}/assets/42`) return Response.redirect(storage);
				return location === storage ? new Response(next) : NOT_FOUND();
			});
			const target = path.join(dir, "ompx");
			await downloadOmpxRelease({ url, version, sha256 }, target);
			expect(await Bun.file(target).text()).toBe(next);
			expect(requests.map(r => r.authorization)).toEqual(["Bearer test-readonly", "Bearer test-readonly", null]);
		} finally {
			if (before === undefined) delete process.env.OMPX_RELEASE_TOKEN;
			else process.env.OMPX_RELEASE_TOKEN = before;
			await fs.rm(dir, { recursive: true, force: true });
		}
	});

	it("binds the exact signed bytes to the requested channel and versioned GitHub asset", () => {
		const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
		const key = publicKey.export({ type: "spki", format: "pem" }).toString();
		const index = { product: "ompx", channel: "nightly", version, assets: { [host]: { file, sha256 } } };
		const bytes = Buffer.from(`${JSON.stringify(index)}\n`);
		const signature = sign("sha256", bytes, privateKey);
		expect(verifyOmpxRelease(bytes, signature, "nightly", key)).toEqual({ version, url, sha256 });
		expect(() => verifyOmpxRelease(bytes.subarray(0, -1), signature, "nightly", key)).toThrow("signature");
		expect(() => verifyOmpxRelease(bytes, signature, "stable", key)).toThrow("index");
	});

	it("shares one channel across startup and CLI without changing a linked OMP config", async () => {
		const state = beginSettingsTest();
		const dir = await fs.mkdtemp(path.join(os.tmpdir(), "ompx-channel-"));
		try {
			setAgentDir(dir);
			setProjectDir(dir);
			const original = path.join(dir, "original.yml");
			const shared = "update:\n  channel: canary\n";
			await Bun.write(original, shared);
			await fs.symlink(original, path.join(dir, "config.yml"));
			await Bun.write(path.join(dir, ".omp", "config.yml"), "update: {channel: stable}\n");
			const config = await Settings.init({ cwd: dir });
			expect(cfgUpdateChannel.get(config)).toBe("nightly");
			const requests = stubFetch(NOT_FOUND);
			const check = { force: false, check: true };
			await expect(runUpdateCommand(check)).rejects.toThrow("channel-nightly");
			await expect(runUpdateCommand({ ...check, channel: "stable" })).rejects.toThrow("ompx update --nightly");
			await expect(fetchOmpxRelease()).rejects.toThrow("channel-nightly");
			cfgUpdateChannel.set(config, "stable");
			await config.flush();
			await expect(fetchOmpxRelease()).rejects.toThrow("Stable is not available");
			await expect(runUpdateCommand(check)).rejects.toThrow("Stable is not available");
			await expect(runUpdateCommand({ ...check, channel: "canary" })).rejects.toThrow("channel-nightly");
			expect(cfgUpdateChannel.get(await Settings.loadReadOnly({ cwd: dir }))).toBe("stable");
			cfgUpdateChannel.set(config, "nightly");
			await config.flush();
			expect(cfgUpdateChannel.provenance(config)).toBe("global");
			await expect(fetchOmpxRelease()).rejects.toThrow("channel-nightly");
			cfgUpdateChannel.unset(config);
			await config.flush();
			expect(await Bun.file(path.join(dir, "ompx.channel")).exists()).toBe(false);
			expect(urlsOf(requests).every(url => url.startsWith(base))).toBe(true);
			expect(await Bun.file(original).text()).toBe(shared);
			expect(await fs.readlink(path.join(dir, "config.yml"))).toBe(original);
		} finally {
			AgentStorage.close();
			restoreSettingsTestState(state);
			await removeWithRetries(dir);
		}
	});

	it("rejects unsigned nightly metadata without falling back to upstream or npm", async () => {
		const state = beginSettingsTest();
		const dir = await fs.mkdtemp(path.join(os.tmpdir(), "ompx-settings-"));
		try {
			setProjectDir(dir);
			setAgentDir(path.join(dir, "agent"));
			const requests = stubFetch(() => Response.json({ version }));
			await expect(runUpdateCommand({ force: false, check: true, channel: "canary" })).rejects.toThrow("signature");
			expect(urlsOf(requests)).toEqual([`${base}/channel-nightly/index.json`, `${base}/channel-nightly/index.sig`]);
		} finally {
			AgentStorage.close();
			restoreSettingsTestState(state);
			await removeWithRetries(dir);
		}
	});

	it.skipIf(process.platform === "win32")(
		"rejects corrupt downloads and restores the target on failed verification",
		async () => {
			const dir = await fs.mkdtemp(path.join(os.tmpdir(), "ompx-install-"));
			try {
				const target = path.join(dir, "ompx");
				const original = `#!/bin/sh\necho ompx/${VERSION}\n`;
				await fs.writeFile(target, original, { mode: 0o755 });
				stubFetch(() => new Response(next));
				await expect(installOmpxBinary(target, { version, url, sha256: "0".repeat(64) })).rejects.toThrow(
					"SHA-256",
				);
				await expect(installOmpxBinary(target, { version: "1.2.3", url, sha256 })).rejects.toThrow("restored");
				expect(await Bun.file(target).text()).toBe(original);
				await installOmpxBinary(target, { version, url, sha256 });
				expect(await Bun.file(target).text()).toBe(next);
				expect(await Bun.file(`${target}.previous`).text()).toBe(original);
			} finally {
				await removeWithRetries(dir);
			}
		},
	);

	it.skipIf(process.platform === "win32")("rolls back offline without touching omp", async () => {
		const dir = await fs.mkdtemp(path.join(os.tmpdir(), "ompx-rollback-"));
		try {
			const target = path.join(dir, "ompx");
			const original = `#!/bin/sh\necho ompx/${VERSION}\n`;
			await fs.writeFile(target, original, { mode: 0o755 });
			await fs.writeFile(`${target}.previous`, next, { mode: 0o755 });
			await fs.writeFile(path.join(dir, "omp"), "untouched");
			const requests = stubFetch(NOT_FOUND);
			expect(await installOmpxBinary(target, undefined)).toBe(version);
			expect(await Bun.file(target).text()).toBe(next);
			expect(await Bun.file(`${target}.previous`).text()).toBe(original);
			expect(await Bun.file(path.join(dir, "omp")).text()).toBe("untouched");
			expect(requests).toEqual([]);
		} finally {
			await removeWithRetries(dir);
		}
	});
});

describe("getLatestRelease on the public registry", () => {
	/** Serves the manifest of the first package name the decoded URL contains. */
	function stubRegistry(manifests: Record<string, unknown>): RecordedRequest[] {
		return stubFetch(url => {
			const decoded = decodeURIComponent(url);
			for (const pkg in manifests) if (decoded.includes(pkg)) return Response.json(manifests[pkg]);
			return NOT_FOUND();
		});
	}

	it("follows omp.rename to the new package and resolves version, dist, and names from its manifest", async () => {
		const requests = stubRegistry({
			"@new/omp": { version: "999.1.0", omp: { dist: "npm" } },
			"@oh-my-pi/pi-coding-agent": {
				version: "999.0.0",
				omp: { dist: "binary", rename: { package: "@new/omp", natives: "@new/natives" } },
			},
		});

		const release = await getLatestRelease({ registries: npmjs });

		expect(release).toMatchObject({
			version: "999.1.0",
			dist: "npm",
			packages: { pkg: "@new/omp", natives: "@new/natives" },
		});
		expect(urlsOf(requests)).toEqual([
			"https://registry.npmjs.org/@oh-my-pi%2fpi-coding-agent/latest",
			"https://registry.npmjs.org/@new%2fomp/latest",
		]);
	});

	it("fetches the canary dist-tag when checking the canary channel", async () => {
		const requests = stubRegistry({ "@oh-my-pi/pi-coding-agent": { version: "999.0.0-canary.1" } });
		await getLatestRelease({ channel: "canary", registries: npmjs });
		expect(urlsOf(requests)).toEqual(["https://registry.npmjs.org/@oh-my-pi%2fpi-coding-agent/canary"]);
	});

	it("ignores a rename pointer that cycles back to an already-visited package", async () => {
		const requests = stubRegistry({
			"@oh-my-pi/pi-coding-agent": { version: "999.0.0", omp: { rename: { package: "@oh-my-pi/pi-coding-agent" } } },
		});

		const release = await getLatestRelease({ registries: npmjs });

		expect(requests).toHaveLength(1);
		expect(release).toMatchObject({
			version: "999.0.0",
			packages: { pkg: "@oh-my-pi/pi-coding-agent", natives: "@oh-my-pi/pi-natives" },
		});
	});

	it("translates Bun's UnsupportedProxyProtocol fetch failure into an actionable CLI message", async () => {
		stubFetch(() => {
			throw new Error(
				'UnsupportedProxyProtocol fetching "https://registry.npmjs.org/@oh-my-pi/pi-coding-agent/latest". ' +
					"For more information, pass `verbose: true` in the second argument to fetch()",
			);
		});

		const message = await getLatestRelease({ timeoutMs: 5000, registries: npmjs }).then(
			() => "",
			(e: unknown) => (e as Error).message,
		);

		// The raw fetch() instruction the CLI user cannot act on must not leak; supported schemes are named instead.
		expect(message).not.toContain("verbose: true");
		expect(message).not.toContain("fetch()");
		expect(message).toMatch(/SOCKS/i);
		expect(message).toMatch(/https?:\/\//i);
	});
});

describe("getLatestRelease configured registry", () => {
	const FEED = "https://npm.corp.example/api/npm/feed/";
	const SHORTCUT = `${FEED}@oh-my-pi%2fpi-coding-agent/latest`;
	const PACKUMENT = `${FEED}@oh-my-pi%2fpi-coding-agent`;
	const feed = () => ({ url: FEED, source: "/home/u/.npmrc", authorization: "Bearer s3cret" });
	const packument = (version: string) => ({
		"dist-tags": { latest: version },
		versions: { [version]: { version, omp: { dist: "binary" } } },
	});

	it("queries the configured feed with its credentials and reports it for the install pin", async () => {
		const requests = stubFetch(() => Response.json({ version: "999.0.0" }));

		const release = await getLatestRelease({ registries: feed });

		expect(requests).toMatchObject([{ url: SHORTCUT, authorization: "Bearer s3cret" }]);
		expect(release.registry).toBe(FEED);
	});

	it.each([
		["the feed does not serve the dist-tag shortcut", NOT_FOUND],
		// A curated tag's empty packument fields must not shadow the real packument.
		[
			"a tagged manifest has empty packument fields",
			() => Response.json({ version: "999.9.0", "dist-tags": {}, versions: {}, time: {} }),
		],
		["the shortcut returns 200 without a version", () => Response.json({ success: false, error: "not found" })],
		["the shortcut returns 200 with a non-JSON body", () => new Response("<html>Nexus</html>", { status: 200 })],
	])("falls back to the full packument when %s", async (_label, shortcut) => {
		const requests = stubFetch(url => (url.endsWith("/latest") ? shortcut() : Response.json(packument("999.2.0"))));

		const release = await getLatestRelease({ registries: feed });

		expect(urlsOf(requests)).toEqual([SHORTCUT, PACKUMENT]);
		expect(release).toMatchObject({ version: "999.2.0", dist: "binary" });
	});

	it("resolves the tagged version when the feed answers the dist-tag shortcut with the full packument", async () => {
		const requests = stubFetch(() => Response.json(packument("999.3.0")));

		const release = await getLatestRelease({ registries: feed });

		expect(urlsOf(requests)).toEqual([SHORTCUT]);
		expect(release).toMatchObject({ version: "999.3.0", dist: "binary" });
	});

	it("surfaces a body-read failure on the shortcut instead of retrying the packument", async () => {
		const requests = stubFetch(
			() =>
				new Response(
					new ReadableStream({
						start(controller) {
							controller.error(new Error("connection reset mid-body"));
						},
					}),
					{ status: 200 },
				),
		);

		await expect(getLatestRelease({ registries: feed })).rejects.toThrow("connection reset mid-body");
		expect(requests).toHaveLength(1);
	});

	it("reports a missing canary dist-tag on the feed as no canary release", async () => {
		stubFetch(url => (url.endsWith("/canary") ? NOT_FOUND() : Response.json(packument("1.0.0"))));

		await expect(getLatestRelease({ channel: "canary", registries: feed })).rejects.toThrow(
			"No canary release has been published",
		);
	});
});
