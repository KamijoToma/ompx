// Runs outside Docker. The container receives only a Unix socket, never the gateway key.
const [socket, model] = Bun.argv.slice(2);
const base = new URL(Bun.env.OMPX_MAGPIE_URL!);
const key = Bun.env.OMPX_MAGPIE_KEY;
if (!key || base.protocol !== "https:" || base.username || base.password || base.search || base.hash) {
	throw new Error("Invalid gateway configuration");
}
base.pathname = `${base.pathname.replace(/\/$/, "")}/chat/completions`;
let remaining = 160;
let blockedUntil = 0;
let throttles = 0;
let pending = false;
Bun.serve({
	unix: socket,
	maxRequestBodySize: 8 * 1024 * 1024,
	async fetch(request, server) {
		server.timeout(request, 0);
		if (request.method !== "POST" || new URL(request.url).pathname !== "/v1/chat/completions") {
			return new Response(null, { status: 403 });
		}
		const body = await request.json();
		if (body?.model !== model || !Array.isArray(body.messages) || --remaining < 0) {
			return new Response(null, { status: 403 });
		}
		// The provider and the agent both retry. During cooldown, reject locally without
		// forwarding any requests, even if a nested task switches its connection.
		if (pending || Date.now() < blockedUntil || throttles >= 2) {
			return new Response("Model gateway in cooldown", { status: 429 });
		}
		pending = true;
		let response: Response;
		try {
			response = await fetch(base, {
				method: "POST",
				redirect: "error",
				signal: AbortSignal.timeout(240_000),
				headers: { authorization: `Bearer ${key}`, "content-type": "application/json" },
				body: JSON.stringify(body),
			});
		} finally {
			pending = false;
		}
		if (!response.ok) {
			if (response.status === 429) {
				throttles++;
				const retry = response.headers.get("retry-after") ?? "";
				const delay = /^\d+$/.test(retry) ? Number(retry) * 1000 : Date.parse(retry) - Date.now();
				blockedUntil = Date.now() + Math.max(60_000, delay || 0);
				const detail = (await response.text()).slice(0, 4096);
				const category = /quota|budget|balance|credit|配额|额度|余额/i.test(detail) ? "quota"
					: /concurren|并发/i.test(detail) ? "concurrency"
					: /capacity|overload/i.test(detail) ? "capacity" : "unspecified";
				process.stderr.write(`Gateway cooldown category=${category} retrySeconds=${Math.ceil((delay || 0) / 1000)}\n`);
			} else {
				await response.body?.cancel();
			}
			process.stderr.write(`Gateway returned HTTP ${response.status}\n`);
			return new Response("Gateway rejected request", { status: response.status });
		}
		throttles = 0;
		return new Response(response.body, { headers: { "content-type": response.headers.get("content-type") ?? "text/event-stream" } });
	},
	error(error) {
		const code = error && typeof error === "object" && "code" in error ? String(error.code) : "UNKNOWN";
		process.stderr.write(`Relay failure ${/^[A-Z_0-9]{1,32}$/.test(code) ? code : "UNKNOWN"}\n`);
		return new Response("Model service unavailable", { status: 502 });
	},
});
process.stdout.write("ready\n");
