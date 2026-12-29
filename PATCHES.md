# OMP-X 补丁看板

发行分支 `dist` [e7aa4b328f](https://github.com/KamijoToma/ompx/commit/e7aa4b328f3a50f346a61094867fa6c8b5bcb63f) · [锁文件](https://github.com/KamijoToma/ompx/blob/e7aa4b328f3a50f346a61094867fa6c8b5bcb63f/ops/patches.lock.json) · 集成基线 [a5437f9f44](https://github.com/can1357/oh-my-pi/commit/a5437f9f4403f4ea4347352bea1a2b22e7a82cd5) · 当前上游 [83588ff441](https://github.com/can1357/oh-my-pi/commit/83588ff44170f7d425c20e3d09a708fb8ee18a76) · 集成时的维护版本 [0b472b450f](https://github.com/KamijoToma/ompx/commit/0b472b450f3607cf9e364303ce8367d059acdc2c)

## 补丁集成情况

| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |
|---|---|---|---|---|---|
| [distribution](https://github.com/KamijoToma/ompx/tree/patch/distribution) | Keep ompx independent from omp. Preserve separate data, signed OMP-X updates and opt-in reporting. | 未登记 | [d22b6eacc6](https://github.com/KamijoToma/ompx/commit/d22b6eacc6e7d91de47226cc81ad5f1111d46afe) | [d22b6eacc6](https://github.com/KamijoToma/ompx/commit/d22b6eacc6e7d91de47226cc81ad5f1111d46afe) | 已集成 |
| [rex-fork](https://github.com/KamijoToma/ompx/tree/patch/rex-fork) | Launch /fork in Rex panes or tabs without interrupting the current session. Respect nested multiplexers, Tern precedence and argv boundaries. | [#21865](https://github.com/can1357/oh-my-pi/pull/21865) 开放 | [792ce3c86b](https://github.com/KamijoToma/ompx/commit/792ce3c86b5644fb8cb8d4969a2c3128c025ca90) | [792ce3c86b](https://github.com/KamijoToma/ompx/commit/792ce3c86b5644fb8cb8d4969a2c3128c025ca90) | 已集成 |
| [stream-recovery](https://github.com/KamijoToma/ompx/tree/patch/stream-recovery) | Recognize transient Codex mid-reply EOF, TLS frame failures and restart closes. Never replay unfinished tools or retry policy or authentication failures. | [#22310](https://github.com/can1357/oh-my-pi/pull/22310) 开放 | [0e8db3de22](https://github.com/KamijoToma/ompx/commit/0e8db3de221e8cc2112061d2dbd8702a8244140f) | [0e8db3de22](https://github.com/KamijoToma/ompx/commit/0e8db3de221e8cc2112061d2dbd8702a8244140f) | 已集成 |
| [proxy-models](https://github.com/KamijoToma/ompx/tree/patch/proxy-models) | Recover reviewed logical model capabilities on proxy routes, preserving exact matches, opaque routes and provider-specific thinking behavior. Keep model policy in KDL. | [#17167](https://github.com/can1357/oh-my-pi/pull/17167) 开放 | [b78179fdfb](https://github.com/KamijoToma/ompx/commit/b78179fdfb32cc9eae26c4693d1a15a385050cb8) | [b78179fdfb](https://github.com/KamijoToma/ompx/commit/b78179fdfb32cc9eae26c4693d1a15a385050cb8) | 已集成 |

## 上游吸收证据

上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。

| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |
|---|---|---|---|---|---|
| `distribution` | — | — | 未检测 | — | — |
| `rex-fork` | [33ee0cb3c9](https://github.com/can1357/oh-my-pi/commit/33ee0cb3c94fe5e0ed623d199b7e2e6ec551b90a) | [792ce3c86b](https://github.com/KamijoToma/ompx/commit/792ce3c86b5644fb8cb8d4969a2c3128c025ca90) | 版本不一致 · 尚无吸收证据 | — | packages/coding-agent/test/terminal-launch.test.ts、packages/coding-agent/test/modes/controllers/fork-command.test.ts、packages/coding-agent/test/interactive-mode-fork-placement.test.ts |
| `stream-recovery` | [33ee0cb3c9](https://github.com/can1357/oh-my-pi/commit/33ee0cb3c94fe5e0ed623d199b7e2e6ec551b90a) | [0e8db3de22](https://github.com/KamijoToma/ompx/commit/0e8db3de221e8cc2112061d2dbd8702a8244140f) | 版本不一致 · 尚无吸收证据 | — | packages/ai/test/error-id.test.ts、packages/ai/test/providers/openai-codex-error.test.ts、packages/coding-agent/test/turn-recovery-replay-unsafe.test.ts、packages/coding-agent/test/interactive-mode-loop-provider-error.test.ts |
| `proxy-models` | [33ee0cb3c9](https://github.com/can1357/oh-my-pi/commit/33ee0cb3c94fe5e0ed623d199b7e2e6ec551b90a) | [b78179fdfb](https://github.com/KamijoToma/ompx/commit/b78179fdfb32cc9eae26c4693d1a15a385050cb8) | 版本不一致 · 尚无吸收证据 | — | packages/catalog/test/gateway-reference.test.ts、packages/coding-agent/test/model-discovery.test.ts |

[吸收检测与验证记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml) · [评审跟进记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml)

## 最近集成与修复

| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |
|---|---|---|---|
| 2026-12-29 02:59 | [#7 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52437414946/attempts/1) | 失败 | 暂无记录 |
| 2026-12-27 23:58 | [#6 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52191493131/attempts/1) | 失败 | 暂无记录 |
| 2026-12-27 09:54 | [#5 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52091094432/attempts/1) | 成功 | [诊断 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161070874240) · [复测 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161071246195) · [诊断 2 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161071571105) · [复测 2 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161072114938) |
| 2026-12-27 09:47 | [#4 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52090283706/attempts/1) | 失败 | [复测 1 失败](https://github.com/KamijoToma/ompx/actions/runs/52090283706/job/161068174043) |
| 2026-12-27 09:33 | [#3 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52088772584/attempts/1) | 成功 | 暂无记录 |

上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。

## 本仓库待处理 PR

暂无开放的 PR。

## 人工操作

[维护说明](https://github.com/KamijoToma/ompx/blob/dist/README.md#维护) · [补丁登记与测试](https://github.com/KamijoToma/ompx/blob/maintenance/ops/patches.json) · [手动运行集成](https://github.com/KamijoToma/ompx/actions/workflows/ompx-sync.yml) · [审核 PR](https://github.com/KamijoToma/ompx/pulls) · [提交问题](https://github.com/KamijoToma/ompx/issues/new) · [发布与回滚](https://github.com/KamijoToma/ompx/actions/workflows/ompx-release.yml)
