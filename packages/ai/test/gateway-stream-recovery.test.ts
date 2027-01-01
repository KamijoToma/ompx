import { expect, it } from "bun:test";
import * as AIError from "@oh-my-pi/pi-ai/error";
import { isRetryableCodexFailureEvent } from "../src/providers/openai-codex-responses";

it.each([
	"nku: connection lost mid-reply (http2: client connection lost)",
	"another-gateway: connection lost mid-reply (unexpected EOF)",
	"connection lost mid-reply (EOF)",
	"gateway websocket: failed to get reader: received close frame: status=1012",
	'Codex: connection lost mid-reply (codex websocket: failed to get reader: received close frame: status = StatusServiceRestart and reason = "")',
	"codex websocket: failed to get reader: received close frame: status = StatusTryAgainLater",
	"codex websocket: failed to get reader: received close frame: status=1012",
	"codex websocket: failed to get reader: received close frame: status = 1013 and reason = busy",
	"ChatGPT: connection lost mid-reply (codex websocket: failed to get reader: failed to read frame header: local error: tls: bad record MAC)",
	"Codex: connection lost mid-reply (codex websocket: failed to get reader: failed to read frame header: EOF)",
	"codex websocket: failed to get reader: received close frame: status = StatusAbnormalClosure",
])("retries a gateway stream drop on both live and persisted paths: %s", errorMessage => {
	const id = AIError.classifyMessage({ errorMessage });
	expect(AIError.is(id, AIError.Flag.Transient)).toBe(true);
	expect(AIError.retriable(id)).toBe(true);
	expect(AIError.isProviderRetryableError(new Error(errorMessage))).toBe(true);
});

it.each([
	"Codex: connection lost mid-reply (websocket closed (1008))",
	"codex websocket: failed to get reader: received close frame: status=1000 and reason = 1012",
	"codex websocket: failed to get reader: received close frame: status = 10130",
	"Codex: connection lost mid-reply (codex websocket: failed to get reader: received close frame: status = StatusPolicyViolation)",
	"Codex: connection lost mid-reply (codex websocket: failed to get reader: received close frame: status = StatusNormalClosure)",
	"ChatGPT: connection lost mid-reply (401 Unauthorized)",
	"nku: connection lost mid-reply (http2: request cancelled)",
])("does not infer a retry from a normal, policy, or auth close: %s", errorMessage => {
	expect(AIError.retriable(AIError.classifyMessage({ errorMessage }))).toBe(false);
	expect(AIError.isProviderRetryableError(new Error(errorMessage))).toBe(false);
	expect(AIError.isTransientStreamDropError(errorMessage)).toBe(false);
});

it.each([
	[
		{
			type: "error",
			error: {
				type: "api_error",
				message:
					"ChatGPT: connection lost mid-reply (codex websocket: failed to get reader: failed to read frame header: local error: tls: bad record MAC)",
			},
		},
		true,
	],
	[{ code: "content_filter", message: "ChatGPT: connection lost mid-reply (unexpected EOF)" }, false],
	[{ error: { code: "authentication_error", message: "Please retry your request shortly" } }, false],
	[{ response: { error: { type: "PERMISSION_ERROR", message: "temporary server error" } } }, false],
	[{ code: "insufficient_quota", message: "service unavailable" }, false],
	[{ code: "context_length_exceeded", message: "processing your request" }, false],
	[{ code: "api_error", message: "codex websocket: failed to get reader: received close frame: status=1013" }, true],
] as const)("respects terminal event codes before gateway retry advice: %p", (event, expected) => {
	expect(isRetryableCodexFailureEvent(event)).toBe(expected);
});
