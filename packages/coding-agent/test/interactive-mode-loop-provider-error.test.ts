import { expect, it, vi } from "bun:test";
import * as path from "node:path";
import { createMockModel, type MockResponse } from "@oh-my-pi/pi-ai/providers/mock";
import { Settings } from "@oh-my-pi/pi-coding-agent/config/settings";
import type { SubmittedUserInput } from "@oh-my-pi/pi-coding-agent/modes/types";
import { convertToLlm } from "@oh-my-pi/pi-coding-agent/session/messages";
import { createModeHarness } from "./helpers/tcodingagen19";

const restart = {
	content: [{ type: "toolCall", id: "interrupted-read", name: "read", arguments: { path: "task.md" } }],
	stopReason: "error",
	errorMessage: "codex websocket: failed to get reader: received close frame: status=1012",
} satisfies MockResponse;
const completed = { content: ["The artifact is ready for review."] };
const partial = "The artifact passed validation.";
const cases: { name: string; enabled: boolean; responses: MockResponse[]; recovered?: "text" | "tool" }[] = [
	{
		name: "pauses an armed loop after a terminal provider error instead of duplicating its @file attachment",
		enabled: false,
		responses: [
			{
				content: [],
				stopReason: "error",
				errorMessage: "This request would exceed your account's rate limit. Please try again later.",
			},
		],
	},
	{
		name: "resumes a partial Codex reply after EOF and advances Loop",
		enabled: true,
		responses: [
			{ content: [partial], stopReason: "error", errorMessage: "Codex: connection lost mid-reply (unexpected EOF)" },
			completed,
		],
		recovered: "text",
	},
	{
		name: "keeps a tool result paired across a Codex restart and advances Loop",
		enabled: true,
		responses: [restart, completed],
		recovered: "tool",
	},
	{ name: "pauses Loop on a restart when retries are disabled", enabled: false, responses: [restart] },
	{
		name: "pauses Loop when the restart retry budget runs out",
		enabled: true,
		responses: [restart, { ...restart, content: [] }],
	},
];

it.each(cases)("$name", async ({ enabled, responses, recovered }) => {
	const model = createMockModel({ responses });
	const { mode, session, dir, ...h } = await createModeHarness({
		setup: ({ authStorage }) => authStorage.keys.setRuntime("anthropic", "test-key"),
		agent: { getApiKey: () => "test-key", convertToLlm, streamFn: model.stream },
		session: () => ({
			settings: Settings.isolated({
				"compaction.enabled": false,
				"retry.enabled": enabled,
				"retry.baseDelayMs": 1,
				"retry.maxRetries": 1,
				"todo.enabled": false,
			}),
		}),
	});
	let pendingInput: Promise<SubmittedUserInput> | undefined;
	try {
		await mode.init({ suppressWelcomeIntro: true });
		await Bun.write(path.join(dir, "task.md"), "Implement the task.\n");
		mode.loopModeEnabled = true;
		mode.loopPrompt = "@task.md";
		await session.prompt("@task.md");
		await session.waitForIdle();

		vi.useFakeTimers();
		const submitted: SubmittedUserInput[] = [];
		pendingInput = mode.getUserInput();
		void pendingInput.then(input => submitted.push(input));
		vi.advanceTimersByTime(800);
		await Promise.resolve();
		await Promise.resolve();
		expect(model.calls).toHaveLength(responses.length);
		expect(mode.loopModePaused).toBe(!recovered);
		if (recovered) {
			expect(submitted.map(input => input.text)).toEqual(["@task.md"]);
			const context = model.calls[1]?.context.messages;
			if (recovered === "text") {
				expect(context?.findLast(m => m.role === "assistant")?.content).toContainEqual(
					expect.objectContaining({ type: "text", text: partial }),
				);
			} else {
				expect(context).toContainEqual(
					expect.objectContaining({ role: "toolResult", toolCallId: "interrupted-read", isError: true }),
				);
			}
		} else {
			expect(submitted).toHaveLength(0);
			expect(mode.loopPrompt).toBeUndefined();
		}
		const mentions = session.sessionManager
			.getBranch()
			.filter(entry => entry.type === "message" && entry.message.role === "fileMention");
		expect(mentions).toHaveLength(1);
	} finally {
		mode.disableLoopMode();
		mode.onInputCallback?.({ text: "", cancelled: true, started: false });
		await pendingInput;
		vi.useRealTimers();
		await h.dispose();
	}
});
