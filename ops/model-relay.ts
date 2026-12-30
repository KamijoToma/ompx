// Runs outside Docker. The container receives only a Unix socket, never the gateway key.
const [socket, model] = Bun.argv.slice(2);
const base = new URL(Bun.env.OMPX_MAGPIE_URL!);
const key = Bun.env.OMPX_MAGPIE_KEY;
if (!key || base.protocol !== "https:" || base.username || base.password || base.search || base.hash) {
	throw new Error("Invalid gateway configuration");
}
base.pathname = `${base.pathname.replace(/\/$/, "")}/chat/completions`;
let remaining = 160;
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
		const response = await fetch(base, {
			method: "POST",
			redirect: "error",
			signal: AbortSignal.timeout(240_000),
			headers: { authorization: `Bearer ${key}`, "content-type": "application/json" },
			body: JSON.stringify(body),
		});
		if (!response.ok) return new Response("Gateway rejected request", { status: response.status });
		return new Response(response.body, { headers: { "content-type": response.headers.get("content-type") ?? "text/event-stream" } });
	},
	error() {
		return new Response("Model service unavailable", { status: 502 });
	},
});
process.stdout.write("ready\n");
