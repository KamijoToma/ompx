# OMP-X 补丁看板

发行分支 `dist` [d09b7ef1eb](https://github.com/KamijoToma/ompx/commit/d09b7ef1eb2951131a18c99d4e8ca7ee52bd2021) · [锁文件](https://github.com/KamijoToma/ompx/blob/d09b7ef1eb2951131a18c99d4e8ca7ee52bd2021/ops/patches.lock.json) · 集成基线 [0e29f2ba75](https://github.com/can1357/oh-my-pi/commit/0e29f2ba758973d9b3bf8f7c7876f8d6711798a7) · 当前上游 [0e29f2ba75](https://github.com/can1357/oh-my-pi/commit/0e29f2ba758973d9b3bf8f7c7876f8d6711798a7) · 集成时的维护版本 [87f76855ec](https://github.com/KamijoToma/ompx/commit/87f76855ecfa4c800e6bc6cac191f316fee0fb04)

## 补丁集成情况

| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |
|---|---|---|---|---|---|
| [distribution](https://github.com/KamijoToma/ompx/tree/patch/distribution) | Keep ompx independent from omp. Preserve separate data, signed OMP-X updates and opt-in reporting. | 未登记 | [66b2071006](https://github.com/KamijoToma/ompx/commit/66b20710060bfb0fa49d77ebbf6b788a3b251efd) | [66b2071006](https://github.com/KamijoToma/ompx/commit/66b20710060bfb0fa49d77ebbf6b788a3b251efd) | 已集成 |
| [rex-fork](https://github.com/KamijoToma/ompx/tree/patch/rex-fork) | Launch /fork in Rex panes or tabs without interrupting the current session. Respect nested multiplexers, Tern precedence and argv boundaries. | [#21865](https://github.com/can1357/oh-my-pi/pull/21865) 开放 | [72596a6368](https://github.com/KamijoToma/ompx/commit/72596a63688537b9f18fb3731f144561ed291ee9) | [72596a6368](https://github.com/KamijoToma/ompx/commit/72596a63688537b9f18fb3731f144561ed291ee9) | 已集成 |
| [stream-recovery](https://github.com/KamijoToma/ompx/tree/patch/stream-recovery) | Recognize transient Codex mid-reply EOF, TLS frame failures and restart closes. Never replay unfinished tools or retry policy or authentication failures. | [#22310](https://github.com/can1357/oh-my-pi/pull/22310) 开放 | [145ca4be50](https://github.com/KamijoToma/ompx/commit/145ca4be5092d1ee46d20ebc15ca4b118cffa2d4) | [145ca4be50](https://github.com/KamijoToma/ompx/commit/145ca4be5092d1ee46d20ebc15ca4b118cffa2d4) | 已集成 |
| [proxy-models](https://github.com/KamijoToma/ompx/tree/patch/proxy-models) | Recover reviewed logical model capabilities on proxy routes, preserving exact matches, opaque routes and provider-specific thinking behavior. Keep model policy in KDL. | [#17167](https://github.com/can1357/oh-my-pi/pull/17167) 开放 | [f4a392bf9d](https://github.com/KamijoToma/ompx/commit/f4a392bf9d3e417f5e8a1916de10de5dedba5ba6) | [f4a392bf9d](https://github.com/KamijoToma/ompx/commit/f4a392bf9d3e417f5e8a1916de10de5dedba5ba6) | 已集成 |

## 上游吸收证据

上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。

| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |
|---|---|---|---|---|---|
| `distribution` | — | — | 未检测 | — | — |
| `rex-fork` | [0e29f2ba75](https://github.com/can1357/oh-my-pi/commit/0e29f2ba758973d9b3bf8f7c7876f8d6711798a7) | [72596a6368](https://github.com/KamijoToma/ompx/commit/72596a63688537b9f18fb3731f144561ed291ee9) | 尚无吸收证据 | — | packages/coding-agent/test/terminal-launch.test.ts、packages/coding-agent/test/modes/controllers/fork-command.test.ts、packages/coding-agent/test/interactive-mode-fork-placement.test.ts |
| `stream-recovery` | [0e29f2ba75](https://github.com/can1357/oh-my-pi/commit/0e29f2ba758973d9b3bf8f7c7876f8d6711798a7) | [145ca4be50](https://github.com/KamijoToma/ompx/commit/145ca4be5092d1ee46d20ebc15ca4b118cffa2d4) | 尚无吸收证据 | — | packages/ai/test/error-id.test.ts、packages/ai/test/providers/openai-codex-error.test.ts、packages/coding-agent/test/turn-recovery-replay-unsafe.test.ts、packages/coding-agent/test/interactive-mode-loop-provider-error.test.ts |
| `proxy-models` | [0e29f2ba75](https://github.com/can1357/oh-my-pi/commit/0e29f2ba758973d9b3bf8f7c7876f8d6711798a7) | [f4a392bf9d](https://github.com/KamijoToma/ompx/commit/f4a392bf9d3e417f5e8a1916de10de5dedba5ba6) | 尚无吸收证据 | — | packages/catalog/test/gateway-reference.test.ts、packages/coding-agent/test/model-discovery.test.ts |

[吸收检测与验证记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml) · [评审跟进记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml)

## 最近集成与修复

| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |
|---|---|---|---|
| 2026-12-30 04:25 | [#16 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52678728601/attempts/1) | 成功 | [诊断 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52678728601/job/163029003799) · [复测 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52678728601/job/163030494096) |
| 2026-12-30 03:55 | [#15 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52674851611/attempts/1) | 失败 | [诊断 1 失败](https://github.com/KamijoToma/ompx/actions/runs/52674851611/job/163016338623) |
| 2026-12-30 03:39 | [#14 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52672663157/attempts/1) | 失败 | [诊断 1 失败](https://github.com/KamijoToma/ompx/actions/runs/52672663157/job/163009428617) |
| 2026-12-30 03:03 | [#13 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52667839449/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/52667839449/job/163005938765) |
| 2026-12-30 02:44 | [#12 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52665289155/attempts/1) | 失败 | 暂无记录 |

上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。

## 本仓库待处理 PR

暂无开放的 PR。

## 人工操作

[维护说明](https://github.com/KamijoToma/ompx/blob/dist/README.md#维护) · [补丁登记与测试](https://github.com/KamijoToma/ompx/blob/maintenance/ops/patches.json) · [手动运行集成](https://github.com/KamijoToma/ompx/actions/workflows/ompx-sync.yml) · [审核 PR](https://github.com/KamijoToma/ompx/pulls) · [提交问题](https://github.com/KamijoToma/ompx/issues/new) · [发布与回滚](https://github.com/KamijoToma/ompx/actions/workflows/ompx-release.yml)
