# OMP-X 补丁看板

发行分支 `dist` [2e2051b263](https://github.com/KamijoToma/ompx/commit/2e2051b263c5d7e8a6a4c2c5760b2d4a60fe7455) · [锁文件](https://github.com/KamijoToma/ompx/blob/2e2051b263c5d7e8a6a4c2c5760b2d4a60fe7455/ops/patches.lock.json) · 集成基线 [ec0a1a5227](https://github.com/can1357/oh-my-pi/commit/ec0a1a5227c62756f6826a15efecdb433c691478) · 当前上游 [ec57302d13](https://github.com/can1357/oh-my-pi/commit/ec57302d1316dac599fd11610135eebd3095c6b1) · 集成时的维护版本 [d967ae452f](https://github.com/KamijoToma/ompx/commit/d967ae452f36d81a40238f4b12a8d7c59ac3d321)

## 补丁集成情况

| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |
|---|---|---|---|---|---|
| [distribution](https://github.com/KamijoToma/ompx/tree/patch/distribution) | Keep ompx independent from omp. Preserve separate data, signed OMP-X updates and opt-in reporting. | 未登记 | [2a2d2de0f1](https://github.com/KamijoToma/ompx/commit/2a2d2de0f1f4d47e79783d7006ac39556be5c5c9) | [2a2d2de0f1](https://github.com/KamijoToma/ompx/commit/2a2d2de0f1f4d47e79783d7006ac39556be5c5c9) | 已集成 |
| [rex-fork](https://github.com/KamijoToma/ompx/tree/patch/rex-fork) | Launch /fork in Rex panes or tabs without interrupting the current session. Respect nested multiplexers, Tern precedence and argv boundaries. | [#21865](https://github.com/can1357/oh-my-pi/pull/21865) 开放 | [e413cd41d9](https://github.com/KamijoToma/ompx/commit/e413cd41d9d4be39ec6835302f047c77b55a45a7) | [e413cd41d9](https://github.com/KamijoToma/ompx/commit/e413cd41d9d4be39ec6835302f047c77b55a45a7) | 已集成 |
| [stream-recovery](https://github.com/KamijoToma/ompx/tree/patch/stream-recovery) | Recognize gateway HTTP/2 disconnects, EOF, TLS frame failures and restart closes across providers. Use upstream recovery without replaying unfinished tools. Respect explicit terminal Codex errors. | [#22310](https://github.com/can1357/oh-my-pi/pull/22310) 开放 | [e9b37570c7](https://github.com/KamijoToma/ompx/commit/e9b37570c7f61c526107a47dd839a528173c3675) | [33f847b694](https://github.com/KamijoToma/ompx/commit/33f847b694f82a69c1f88e16754d4c11d16ca20a) | 提交不一致 |
| [proxy-models](https://github.com/KamijoToma/ompx/tree/patch/proxy-models) | Recover reviewed logical model capabilities on proxy routes, preserving exact matches, opaque routes and provider-specific thinking behavior. Keep model policy in KDL. | [#17167](https://github.com/can1357/oh-my-pi/pull/17167) 开放 | [6f1fbcd96f](https://github.com/KamijoToma/ompx/commit/6f1fbcd96f4e57950f3cdf7c88aa1d785f93f784) | [6f1fbcd96f](https://github.com/KamijoToma/ompx/commit/6f1fbcd96f4e57950f3cdf7c88aa1d785f93f784) | 已集成 |
| [layerfs](https://github.com/KamijoToma/ompx/tree/patch/layerfs) | Add an experimental LayerFS isolation backend for task subagents and /wt sessions using host-mounted Branches, OMP lifecycle and records, Git delta handoff and recovery. | 未登记 | [6b7b396015](https://github.com/KamijoToma/ompx/commit/6b7b396015a253f72f1c48f3ac47d247b8fb9efa) | — | 未集成 |

## 上游吸收证据

上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。

| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |
|---|---|---|---|---|---|
| `distribution` | — | — | 未检测 | — | — |
| `rex-fork` | [ec57302d13](https://github.com/can1357/oh-my-pi/commit/ec57302d1316dac599fd11610135eebd3095c6b1) | [e413cd41d9](https://github.com/KamijoToma/ompx/commit/e413cd41d9d4be39ec6835302f047c77b55a45a7) | 尚无吸收证据 | — | packages/coding-agent/test/terminal-launch.test.ts、packages/coding-agent/test/modes/controllers/fork-command.test.ts、packages/coding-agent/test/interactive-mode-fork-placement.test.ts |
| `stream-recovery` | [ec57302d13](https://github.com/can1357/oh-my-pi/commit/ec57302d1316dac599fd11610135eebd3095c6b1) | [e9b37570c7](https://github.com/KamijoToma/ompx/commit/e9b37570c7f61c526107a47dd839a528173c3675) | 尚无吸收证据 | — | packages/ai/test/error-id.test.ts、packages/ai/test/providers/openai-codex-error.test.ts、packages/ai/test/gateway-stream-recovery.test.ts、packages/coding-agent/test/turn-recovery-replay-unsafe.test.ts、packages/coding-agent/test/interactive-mode-loop-provider-error.test.ts |
| `proxy-models` | [ec57302d13](https://github.com/can1357/oh-my-pi/commit/ec57302d1316dac599fd11610135eebd3095c6b1) | [6f1fbcd96f](https://github.com/KamijoToma/ompx/commit/6f1fbcd96f4e57950f3cdf7c88aa1d785f93f784) | 尚无吸收证据 | — | packages/catalog/test/gateway-reference.test.ts、packages/coding-agent/test/model-discovery.test.ts |
| `layerfs` | [ec57302d13](https://github.com/can1357/oh-my-pi/commit/ec57302d1316dac599fd11610135eebd3095c6b1) | [6b7b396015](https://github.com/KamijoToma/ompx/commit/6b7b396015a253f72f1c48f3ac47d247b8fb9efa) | 尚无吸收证据 | — | packages/coding-agent/test/task/layerfs.test.ts |

[吸收检测与验证记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml) · [评审跟进记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml)

## 最近集成与修复

| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |
|---|---|---|---|
| 2027-01-01 10:40 | [#21 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/53127005394/attempts/1) | 运行中 | 暂无记录 |
| 2027-01-01 10:28 | [#20 · 第 3 次](https://github.com/KamijoToma/ompx/actions/runs/53125673734/attempts/3) | pending | 暂无记录 |
| 2027-01-01 01:25 | [#19 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/53068967893/attempts/1) | 失败 | 暂无记录 |
| 2026-12-31 01:05 | [#18 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52875743885/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/52875743885/job/163702380395) |
| 2026-12-30 13:41 | [#17 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52762059807/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/52762059807/job/163324242861) |

上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。

## 本仓库待处理 PR

暂无开放的 PR。

## 人工操作

[维护说明](https://github.com/KamijoToma/ompx/blob/dist/README.md#维护) · [补丁登记与测试](https://github.com/KamijoToma/ompx/blob/maintenance/ops/patches.json) · [手动运行集成](https://github.com/KamijoToma/ompx/actions/workflows/ompx-sync.yml) · [审核 PR](https://github.com/KamijoToma/ompx/pulls) · [提交问题](https://github.com/KamijoToma/ompx/issues/new) · [发布与回滚](https://github.com/KamijoToma/ompx/actions/workflows/ompx-release.yml)
