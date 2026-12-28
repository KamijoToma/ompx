# OMP-X 补丁看板

发行分支 `dist` [4a39530e59](https://github.com/KamijoToma/ompx/commit/4a39530e59b29363b7db5dc6490b862b2d638954) · [锁文件](https://github.com/KamijoToma/ompx/blob/4a39530e59b29363b7db5dc6490b862b2d638954/ops/patches.lock.json) · 集成基线 [a5437f9f44](https://github.com/can1357/oh-my-pi/commit/a5437f9f4403f4ea4347352bea1a2b22e7a82cd5) · 当前上游 [d8edcc4c42](https://github.com/can1357/oh-my-pi/commit/d8edcc4c42890dfdf11f680017a0f041fe141057) · 集成时的维护版本 [06cbf08386](https://github.com/KamijoToma/ompx/commit/06cbf08386e1e29189a6a9b0031066733ddc5f5c)

## 补丁集成情况

| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |
|---|---|---|---|---|---|
| [distribution](https://github.com/KamijoToma/ompx/tree/patch/distribution) | Keep ompx independent from omp. Preserve separate data, signed OMP-X updates and opt-in reporting. | 未登记 | [ceb8d17aa1](https://github.com/KamijoToma/ompx/commit/ceb8d17aa15fd621abd41fdacf322ff240c75abc) | [ceb8d17aa1](https://github.com/KamijoToma/ompx/commit/ceb8d17aa15fd621abd41fdacf322ff240c75abc) | 已集成 |
| [rex-fork](https://github.com/KamijoToma/ompx/tree/patch/rex-fork) | Launch /fork in Rex panes or tabs without interrupting the current session. Respect nested multiplexers, Tern precedence and argv boundaries. | [#21865](https://github.com/can1357/oh-my-pi/pull/21865) 开放 | [792ce3c86b](https://github.com/KamijoToma/ompx/commit/792ce3c86b5644fb8cb8d4969a2c3128c025ca90) | [792ce3c86b](https://github.com/KamijoToma/ompx/commit/792ce3c86b5644fb8cb8d4969a2c3128c025ca90) | 已集成 |
| [stream-recovery](https://github.com/KamijoToma/ompx/tree/patch/stream-recovery) | Recognize transient Codex mid-reply EOF, TLS frame failures and restart closes. Never replay unfinished tools or retry policy or authentication failures. | [#22310](https://github.com/can1357/oh-my-pi/pull/22310) 开放 | [0e8db3de22](https://github.com/KamijoToma/ompx/commit/0e8db3de221e8cc2112061d2dbd8702a8244140f) | [0e8db3de22](https://github.com/KamijoToma/ompx/commit/0e8db3de221e8cc2112061d2dbd8702a8244140f) | 已集成 |
| [proxy-models](https://github.com/KamijoToma/ompx/tree/patch/proxy-models) | Recover reviewed logical model capabilities on proxy routes, preserving exact matches, opaque routes and provider-specific thinking behavior. Keep model policy in KDL. | [#17167](https://github.com/can1357/oh-my-pi/pull/17167) 开放 | [b78179fdfb](https://github.com/KamijoToma/ompx/commit/b78179fdfb32cc9eae26c4693d1a15a385050cb8) | [b78179fdfb](https://github.com/KamijoToma/ompx/commit/b78179fdfb32cc9eae26c4693d1a15a385050cb8) | 已集成 |

## 上游吸收证据

上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。

| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |
|---|---|---|---|---|---|
| `distribution` | — | — | 未检测 | — | — |
| `rex-fork` | [d8edcc4c42](https://github.com/can1357/oh-my-pi/commit/d8edcc4c42890dfdf11f680017a0f041fe141057) | [792ce3c86b](https://github.com/KamijoToma/ompx/commit/792ce3c86b5644fb8cb8d4969a2c3128c025ca90) | 尚无吸收证据 | — | packages/coding-agent/test/terminal-launch.test.ts、packages/coding-agent/test/modes/controllers/fork-command.test.ts、packages/coding-agent/test/interactive-mode-fork-placement.test.ts |
| `stream-recovery` | [d8edcc4c42](https://github.com/can1357/oh-my-pi/commit/d8edcc4c42890dfdf11f680017a0f041fe141057) | [0e8db3de22](https://github.com/KamijoToma/ompx/commit/0e8db3de221e8cc2112061d2dbd8702a8244140f) | 尚无吸收证据 | — | packages/ai/test/error-id.test.ts、packages/ai/test/providers/openai-codex-error.test.ts、packages/coding-agent/test/turn-recovery-replay-unsafe.test.ts、packages/coding-agent/test/interactive-mode-loop-provider-error.test.ts |
| `proxy-models` | [d8edcc4c42](https://github.com/can1357/oh-my-pi/commit/d8edcc4c42890dfdf11f680017a0f041fe141057) | [b78179fdfb](https://github.com/KamijoToma/ompx/commit/b78179fdfb32cc9eae26c4693d1a15a385050cb8) | 尚无吸收证据 | — | packages/catalog/test/gateway-reference.test.ts、packages/coding-agent/test/model-discovery.test.ts |

[吸收检测与验证记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml) · [评审跟进记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml)

## 最近集成与修复

| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |
|---|---|---|---|
| 2026-12-27 23:58 | [#6 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52191493131/attempts/1) | 失败 | 暂无记录 |
| 2026-12-27 09:54 | [#5 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52091094432/attempts/1) | 成功 | [诊断 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161070874240) · [复测 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161071246195) · [诊断 2 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161071571105) · [复测 2 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161072114938) |
| 2026-12-27 09:47 | [#4 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52090283706/attempts/1) | 失败 | [复测 1 失败](https://github.com/KamijoToma/ompx/actions/runs/52090283706/job/161068174043) |
| 2026-12-27 09:33 | [#3 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52088772584/attempts/1) | 成功 | 暂无记录 |
| 2026-12-27 09:19 | [#2 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52087157617/attempts/1) | 成功 | 暂无记录 |

上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。

## 本仓库待处理 PR

暂无开放的 PR。

## 人工操作

[维护说明](https://github.com/KamijoToma/ompx/blob/dist/README.md#维护) · [补丁登记与测试](https://github.com/KamijoToma/ompx/blob/maintenance/ops/patches.json) · [手动运行集成](https://github.com/KamijoToma/ompx/actions/workflows/ompx-sync.yml) · [审核 PR](https://github.com/KamijoToma/ompx/pulls) · [提交问题](https://github.com/KamijoToma/ompx/issues/new) · [发布与回滚](https://github.com/KamijoToma/ompx/actions/workflows/ompx-release.yml)
