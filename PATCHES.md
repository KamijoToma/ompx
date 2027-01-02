# OMP-X 补丁看板

发行分支 `dist` [26a984e57f](https://github.com/KamijoToma/ompx/commit/26a984e57f3c1ea8534fb0f22065563b22ecc201) · [锁文件](https://github.com/KamijoToma/ompx/blob/26a984e57f3c1ea8534fb0f22065563b22ecc201/ops/patches.lock.json) · 集成基线 [0bbe822510](https://github.com/can1357/oh-my-pi/commit/0bbe8225108da134004946c09b6b6bd02e32cd27) · 当前上游 [158352f00f](https://github.com/can1357/oh-my-pi/commit/158352f00fe7c62640a0fd00baa4b9b84a4f5534) · 集成时的维护版本 [bcbc5728f7](https://github.com/KamijoToma/ompx/commit/bcbc5728f7113c2cf13a8c012c58a86c0b311b44)

## 补丁集成情况

| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |
|---|---|---|---|---|---|
| [distribution](https://github.com/KamijoToma/ompx/tree/patch/distribution) | Keep ompx independent from omp. Preserve separate data, signed OMP-X updates and opt-in reporting. | 未登记 | [a0000b3d1f](https://github.com/KamijoToma/ompx/commit/a0000b3d1fe6b72c199c4d517f2e7d06c843222d) | [a0000b3d1f](https://github.com/KamijoToma/ompx/commit/a0000b3d1fe6b72c199c4d517f2e7d06c843222d) | 已集成 |
| [rex-fork](https://github.com/KamijoToma/ompx/tree/patch/rex-fork) | Launch /fork in Rex panes or tabs without interrupting the current session. Respect nested multiplexers, Tern precedence and argv boundaries. | [#21865](https://github.com/can1357/oh-my-pi/pull/21865) 开放 | [064519e068](https://github.com/KamijoToma/ompx/commit/064519e068fc409119a5b6ac2250c82872f83892) | [064519e068](https://github.com/KamijoToma/ompx/commit/064519e068fc409119a5b6ac2250c82872f83892) | 已集成 |
| [stream-recovery](https://github.com/KamijoToma/ompx/tree/patch/stream-recovery) | Recognize gateway HTTP/2 disconnects, EOF, TLS frame failures and restart closes across providers. Use upstream recovery without replaying unfinished tools. Respect explicit terminal Codex errors. | [#22310](https://github.com/can1357/oh-my-pi/pull/22310) 开放 | [e2f8386db1](https://github.com/KamijoToma/ompx/commit/e2f8386db1fe42b9d6ba1171450043a940d72c95) | [e2f8386db1](https://github.com/KamijoToma/ompx/commit/e2f8386db1fe42b9d6ba1171450043a940d72c95) | 已集成 |
| [proxy-models](https://github.com/KamijoToma/ompx/tree/patch/proxy-models) | Recover reviewed logical model capabilities on proxy routes, preserving exact matches, opaque routes and provider-specific thinking behavior. Keep model policy in KDL. | [#17167](https://github.com/can1357/oh-my-pi/pull/17167) 开放 | [674a4fbe94](https://github.com/KamijoToma/ompx/commit/674a4fbe94535ec372fd6d933d3c80f52b3e811d) | [674a4fbe94](https://github.com/KamijoToma/ompx/commit/674a4fbe94535ec372fd6d933d3c80f52b3e811d) | 已集成 |
| [layerfs](https://github.com/KamijoToma/ompx/tree/patch/layerfs) | Add an experimental LayerFS isolation backend for task subagents and /wt sessions using host-mounted Branches, OMP lifecycle and records, Git delta handoff and recovery. | 未登记 | [0075d887f3](https://github.com/KamijoToma/ompx/commit/0075d887f3ee9b7945d3e7c8b7c8c4b5a4f97078) | [0075d887f3](https://github.com/KamijoToma/ompx/commit/0075d887f3ee9b7945d3e7c8b7c8c4b5a4f97078) | 已集成 |

## 上游吸收证据

上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。

| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |
|---|---|---|---|---|---|
| `distribution` | — | — | 未检测 | — | — |
| `rex-fork` | [158352f00f](https://github.com/can1357/oh-my-pi/commit/158352f00fe7c62640a0fd00baa4b9b84a4f5534) | [064519e068](https://github.com/KamijoToma/ompx/commit/064519e068fc409119a5b6ac2250c82872f83892) | 尚无吸收证据 | — | packages/coding-agent/test/terminal-launch.test.ts、packages/coding-agent/test/modes/controllers/fork-command.test.ts、packages/coding-agent/test/interactive-mode-fork-placement.test.ts |
| `stream-recovery` | [158352f00f](https://github.com/can1357/oh-my-pi/commit/158352f00fe7c62640a0fd00baa4b9b84a4f5534) | [e2f8386db1](https://github.com/KamijoToma/ompx/commit/e2f8386db1fe42b9d6ba1171450043a940d72c95) | 尚无吸收证据 | — | packages/ai/test/error-id.test.ts、packages/ai/test/providers/openai-codex-error.test.ts、packages/ai/test/gateway-stream-recovery.test.ts、packages/coding-agent/test/turn-recovery-replay-unsafe.test.ts、packages/coding-agent/test/interactive-mode-loop-provider-error.test.ts |
| `proxy-models` | [158352f00f](https://github.com/can1357/oh-my-pi/commit/158352f00fe7c62640a0fd00baa4b9b84a4f5534) | [674a4fbe94](https://github.com/KamijoToma/ompx/commit/674a4fbe94535ec372fd6d933d3c80f52b3e811d) | 尚无吸收证据 | — | packages/catalog/test/gateway-reference.test.ts、packages/coding-agent/test/model-discovery.test.ts |
| `layerfs` | [158352f00f](https://github.com/can1357/oh-my-pi/commit/158352f00fe7c62640a0fd00baa4b9b84a4f5534) | [0075d887f3](https://github.com/KamijoToma/ompx/commit/0075d887f3ee9b7945d3e7c8b7c8c4b5a4f97078) | 尚无吸收证据 | — | packages/coding-agent/test/task/layerfs.test.ts |

[吸收检测与验证记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml) · [评审跟进记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml)

## 最近集成与修复

| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |
|---|---|---|---|
| 2027-01-02 01:13 | [#24 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/53227999124/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/53227999124/job/164843588581) |
| 2027-01-01 12:54 | [#23 · 第 2 次](https://github.com/KamijoToma/ompx/actions/runs/53141292818/attempts/2) | 失败 | [诊断 1 失败](https://github.com/KamijoToma/ompx/actions/runs/53141292818/job/164564582932) |
| 2027-01-01 12:24 | [#22 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/53138059075/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/53138059075/job/164558684343) |
| 2027-01-01 10:40 | [#21 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/53127005394/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/53127005394/job/164523913005) |
| 2027-01-01 10:28 | [#20 · 第 3 次](https://github.com/KamijoToma/ompx/actions/runs/53125673734/attempts/3) | 已取消 | 暂无记录 |

上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。

## 本仓库待处理 PR

暂无开放的 PR。

## 人工操作

[维护说明](https://github.com/KamijoToma/ompx/blob/dist/README.md#维护) · [补丁登记与测试](https://github.com/KamijoToma/ompx/blob/maintenance/ops/patches.json) · [手动运行集成](https://github.com/KamijoToma/ompx/actions/workflows/ompx-sync.yml) · [审核 PR](https://github.com/KamijoToma/ompx/pulls) · [提交问题](https://github.com/KamijoToma/ompx/issues/new) · [发布与回滚](https://github.com/KamijoToma/ompx/actions/workflows/ompx-release.yml)
