# OMP-X 补丁看板

发行分支 `dist` [4d5a58e803](https://github.com/KamijoToma/ompx/commit/4d5a58e80374ff648516a14de10bce630d932e08) · [锁文件](https://github.com/KamijoToma/ompx/blob/4d5a58e80374ff648516a14de10bce630d932e08/ops/patches.lock.json) · 集成基线 [7ad50dc4aa](https://github.com/can1357/oh-my-pi/commit/7ad50dc4aad44c9448fd45a6c15fb8c510dd04b0) · 当前上游 [7ad50dc4aa](https://github.com/can1357/oh-my-pi/commit/7ad50dc4aad44c9448fd45a6c15fb8c510dd04b0) · 集成时的维护版本 [7c06baccd9](https://github.com/KamijoToma/ompx/commit/7c06baccd91f12e5964c1db05d735b2278586240)

## 补丁集成情况

| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |
|---|---|---|---|---|---|
| [distribution](https://github.com/KamijoToma/ompx/tree/patch/distribution) | Keep ompx independent from omp. Preserve separate data, signed OMP-X updates and opt-in reporting. | 未登记 | [8fd53d1f53](https://github.com/KamijoToma/ompx/commit/8fd53d1f53eecb60b55378132260ed2841be054d) | [8fd53d1f53](https://github.com/KamijoToma/ompx/commit/8fd53d1f53eecb60b55378132260ed2841be054d) | 已集成 |
| [rex-fork](https://github.com/KamijoToma/ompx/tree/patch/rex-fork) | Launch /fork in Rex panes or tabs without interrupting the current session. Respect nested multiplexers, Tern precedence and argv boundaries. | [#21865](https://github.com/can1357/oh-my-pi/pull/21865) 开放 | [21f5fdee05](https://github.com/KamijoToma/ompx/commit/21f5fdee052f4169795d3d3150d2e0c8ccabc5a3) | [21f5fdee05](https://github.com/KamijoToma/ompx/commit/21f5fdee052f4169795d3d3150d2e0c8ccabc5a3) | 已集成 |
| [stream-recovery](https://github.com/KamijoToma/ompx/tree/patch/stream-recovery) | Recognize transient Codex mid-reply EOF, TLS frame failures and restart closes. Never replay unfinished tools or retry policy or authentication failures. | [#22310](https://github.com/can1357/oh-my-pi/pull/22310) 开放 | [8da09303dd](https://github.com/KamijoToma/ompx/commit/8da09303dda52c8ba3ee8386dd01f294e9bbabd5) | [8da09303dd](https://github.com/KamijoToma/ompx/commit/8da09303dda52c8ba3ee8386dd01f294e9bbabd5) | 已集成 |
| [proxy-models](https://github.com/KamijoToma/ompx/tree/patch/proxy-models) | Recover reviewed logical model capabilities on proxy routes, preserving exact matches, opaque routes and provider-specific thinking behavior. Keep model policy in KDL. | [#17167](https://github.com/can1357/oh-my-pi/pull/17167) 开放 | [c7a749e5bf](https://github.com/KamijoToma/ompx/commit/c7a749e5bffa48a9aa068d8160009e0564474d56) | [c7a749e5bf](https://github.com/KamijoToma/ompx/commit/c7a749e5bffa48a9aa068d8160009e0564474d56) | 已集成 |

## 上游吸收证据

上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。

| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |
|---|---|---|---|---|---|
| `distribution` | — | — | 未检测 | — | — |
| `rex-fork` | [7ad50dc4aa](https://github.com/can1357/oh-my-pi/commit/7ad50dc4aad44c9448fd45a6c15fb8c510dd04b0) | [21f5fdee05](https://github.com/KamijoToma/ompx/commit/21f5fdee052f4169795d3d3150d2e0c8ccabc5a3) | 尚无吸收证据 | — | packages/coding-agent/test/terminal-launch.test.ts、packages/coding-agent/test/modes/controllers/fork-command.test.ts、packages/coding-agent/test/interactive-mode-fork-placement.test.ts |
| `stream-recovery` | [7ad50dc4aa](https://github.com/can1357/oh-my-pi/commit/7ad50dc4aad44c9448fd45a6c15fb8c510dd04b0) | [8da09303dd](https://github.com/KamijoToma/ompx/commit/8da09303dda52c8ba3ee8386dd01f294e9bbabd5) | 尚无吸收证据 | — | packages/ai/test/error-id.test.ts、packages/ai/test/providers/openai-codex-error.test.ts、packages/coding-agent/test/turn-recovery-replay-unsafe.test.ts、packages/coding-agent/test/interactive-mode-loop-provider-error.test.ts |
| `proxy-models` | [7ad50dc4aa](https://github.com/can1357/oh-my-pi/commit/7ad50dc4aad44c9448fd45a6c15fb8c510dd04b0) | [c7a749e5bf](https://github.com/KamijoToma/ompx/commit/c7a749e5bffa48a9aa068d8160009e0564474d56) | 尚无吸收证据 | — | packages/catalog/test/gateway-reference.test.ts、packages/coding-agent/test/model-discovery.test.ts |

[吸收检测与验证记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml) · [评审跟进记录](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml)

## 最近集成与修复

| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |
|---|---|---|---|
| 2026-12-29 08:18 | [#9 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52480353912/attempts/1) | 成功 | [发布 成功](https://github.com/KamijoToma/ompx/actions/runs/52480353912/job/162367643861) |
| 2026-12-29 07:47 | [#8 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52475773643/attempts/1) | 失败 | [发布 失败](https://github.com/KamijoToma/ompx/actions/runs/52475773643/job/162350175374) |
| 2026-12-29 02:59 | [#7 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52437414946/attempts/1) | 失败 | 暂无记录 |
| 2026-12-27 23:58 | [#6 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52191493131/attempts/1) | 失败 | 暂无记录 |
| 2026-12-27 09:54 | [#5 · 第 1 次](https://github.com/KamijoToma/ompx/actions/runs/52091094432/attempts/1) | 成功 | [诊断 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161070874240) · [复测 1 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161071246195) · [诊断 2 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161071571105) · [复测 2 成功](https://github.com/KamijoToma/ompx/actions/runs/52091094432/job/161072114938) |

上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。

## 本仓库待处理 PR

暂无开放的 PR。

## 人工操作

[维护说明](https://github.com/KamijoToma/ompx/blob/dist/README.md#维护) · [补丁登记与测试](https://github.com/KamijoToma/ompx/blob/maintenance/ops/patches.json) · [手动运行集成](https://github.com/KamijoToma/ompx/actions/workflows/ompx-sync.yml) · [审核 PR](https://github.com/KamijoToma/ompx/pulls) · [提交问题](https://github.com/KamijoToma/ompx/issues/new) · [发布与回滚](https://github.com/KamijoToma/ompx/actions/workflows/ompx-release.yml)
