# OMPX

**[下载最新 Nightly / Download Nightly](https://github.com/KamijoToma/ompx/releases/tag/channel-nightly)** · [中英文更新说明 / Release notes](https://github.com/KamijoToma/ompx/releases) · [反馈问题 / Issues](https://github.com/KamijoToma/ompx/issues)

OMPX 是 [Oh My Pi](https://github.com/can1357/oh-my-pi) 的独立发行版。下载对应平台的可执行文件即可使用，无需安装 Bun 或 Rust。GitHub 自动生成的 Source code 压缩包只包含源码。

| 系统 / OS | x64 | ARM64 |
|---|---|---|
| Linux (glibc) | [Linux x64](https://github.com/KamijoToma/ompx/releases/download/channel-nightly/ompx-linux-x64) | [Linux ARM64](https://github.com/KamijoToma/ompx/releases/download/channel-nightly/ompx-linux-arm64) |
| macOS | [Intel](https://github.com/KamijoToma/ompx/releases/download/channel-nightly/ompx-darwin-x64) | [Apple Silicon](https://github.com/KamijoToma/ompx/releases/download/channel-nightly/ompx-darwin-arm64) |
| Windows | [Windows x64 .exe](https://github.com/KamijoToma/ompx/releases/download/channel-nightly/ompx-windows-x64.exe) | — |

<a id="install"></a>
## 一键安装 / Quick install

**macOS 和 Linux** · Bash、curl、jq、OpenSSL

```bash
curl -fsSL https://raw.githubusercontent.com/KamijoToma/ompx/dist/scripts/install.sh | bash -s -- --nightly
```

**Windows x64** · PowerShell 7.5+

```powershell
& ([scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/KamijoToma/ompx/dist/scripts/install.ps1)))
```

安装器先验证发布索引的 RSA 签名，再校验对应版本的 SHA-256。默认安装到 `~/.local/bin`，可用 `OMPX_INSTALL_DIR` 更改目录。将该目录加入 PATH 后执行 `ompx --version`。也可以直接运行 `~/.local/bin/ompx`，Windows 使用 `& "$HOME\.local\bin\ompx.exe"`。手动下载的 Unix 文件需先执行 `chmod +x`。macOS 使用本地签名，未经 Apple 公证。Windows 未使用 Authenticode 签名。

The installers verify the signed index and SHA-256 before installing to `~/.local/bin`. Add that directory to PATH and run `ompx`. Use the versioned links in each release for reproducible downloads. Nightly links track the current build.

[检查 Bash 安装器](scripts/install.sh) · [检查 PowerShell 安装器](scripts/install.ps1) · [当前补丁](ops/patches.lock.json) · [上游使用说明](https://github.com/can1357/oh-my-pi/blob/main/README.zh-CN.md)

## 使用

OMPX 默认将用户数据保存在 `~/.ompx` 或对应的 XDG 目录，兼容项目中的 `.omp`。只在可信项目中启用扩展。卸载时删除安装目录内的 `ompx` 或 `ompx.exe` 即可保留用户数据。

- `ompx config import-omp` 在首次配置前导入官方默认配置中的模型角色、主题名和思考偏好。不会复制凭据、会话或上报授权。
- `ompx update` 默认跟踪 Nightly。安装器把渠道保存在可执行文件旁的 `ompx.channel`（Windows 为 `ompx.exe.channel`），与 OMP 的 `config.yml` 独立。`ompx update --nightly` 和 `ompx update --stable` 在成功后切换渠道，`--check` 只检查。Stable 尚未发布时请使用 Nightly。私有仓库更新需要仅可读取本仓库内容的 `OMPX_RELEASE_TOKEN`，只在更新命令的环境中提供。
- `ompx update --rollback` 恢复上一个已备份的二进制并关闭自动更新。
- 自动问题报告默认关闭。请勿将密钥和未脱敏的会话内容贴到 Issues。

## 维护

[补丁状态面板](https://github.com/KamijoToma/ompx/blob/status/PATCHES.md) · [评审与讨论](https://github.com/KamijoToma/ompx/actions/workflows/ompx-follow.yml) · [上游吸收检测](https://github.com/KamijoToma/ompx/actions/workflows/ompx-status.yml)

新 Issue、PR 对话和人工评论会触发自动跟进。每 15 分钟补查近三天的评论、Review 和行内讨论。直接在托管的修复 PR 中提出具体修改即可，提问只会得到答复。只有拥有写权限的维护者能请求代码变更。Bot 在原修复分支追加提交前会检查提交版本、重建集成候选并运行测试。验证失败时保留原分支。Bot 不会批准、合并或关闭 PR。

每日及集成结束后，系统核对上游合并记录和源码差异，并更新面板。有吸收证据时，系统在官方源码上运行补丁回归测试。通过后只提交移除登记项的 PR，保留原补丁分支。依赖关系、部分吸收和测试覆盖范围需要人工核对。

`main` 镜像上游。基于 `main` 创建线性的 `patch/<id>` 功能分支。在 `maintenance` 的 `ops/patches.json` 中登记意图、依赖、允许自动修复的文件和行为测试。所有登记的补丁都是必选项，依赖决定集成顺序。每个分支只包含自己的改动。

`dist` 只接收验证后的候选快照。每日北京时间 04:17 执行集成，失败时查看 Actions 日志，在对应补丁分支解决冲突，再手动运行 OMP-X daily integration。成功重写的旧补丁保留在 `snapshot/<dist SHA>/<id>`。不要直接修改 `dist` 中复制的维护文件。

保护 `maintenance`、`dist` 和 `main`，限制 `ompx-release`、`ompx-maintenance` 和 `ompx-publisher` 环境只允许 `dist` 部署。`ompx-publisher` 的 `OMPX_PUBLISH_SSH_KEY` 专供验证后的原子推送，以便同步官方工作流文件。轮换部署密钥时同步更新 `ops/sync.yml` 中的公钥指纹。仅在发布环境设置 `OMPX_RELEASE_PRIVATE_KEY`。完成签名和权限验证后设置仓库变量 `OMPX_NIGHTLY=enabled`。

维护环境变量 `OMPX_MAGPIE_URL` 指向兼容 OpenAI 的 HTTPS `/v1` 地址，环境密钥 `OMPX_MAGPIE_KEY` 仅授权 Kimi K3.2 Flash 和 ZCode GLM-5.3-Flash。OMP CLI 在临时目录内禁用工具和会话，按顺序调用这两条路线。主路线超时、调用失败或返回空响应时才切换。遇到拒绝或内容校验失败则停止。手动运行及每周二、五的定时任务使用合成冲突检查两条路线。

遇到补丁冲突时，Bot 自动启动 OMP。模型可以按需查询上游源码、测试和调用位置，在 `source_paths` 或 `repair_paths` 登记的源码冲突块内提出修改。已登记的替换由模型核对，其他源码改动需要 GLM 独立审查。未登记的文件和受保护的路径停止自动集成。

`package.json` 冲突按字段处理。OMP 选择字段来源，控制器只允许下游保留品牌、链接与命令名，版本、依赖和脚本跟随上游。代理模型的 `rules.json` 由无密钥的独立任务从合并后的 KDL 重建，集成时核对输入，验证任务再次生成并比对结果。

模型不能运行任意命令、操作 Git 或读取发布凭据。独立 CI 构建并运行补丁测试，只有验证通过的候选才能提交。发布任务只允许 `main` 和 `dist` 快进，补丁重写要求原提交仍匹配并在同一事务中创建旧版快照。不接受删除分支或修改维护工作流的修复。

在 Actions 的 `source-repairs-*` 工件中下载 `review-*.diff` 审查候选。`verified-*.diff` 仍须通过构建与测试。差异保留 14 天，模型拒绝或没有有效候选时不会生成差异。构建或测试失败时，可从 `integration-*` 工件下载完整候选，保留 7 天。

### 构建失败与修复 PR

`patch/rex-fork`、`patch/stream-recovery`、`patch/proxy-models` 分别跟踪上游 [#21865](https://github.com/can1357/oh-my-pi/pull/21865)、[#22310](https://github.com/can1357/oh-my-pi/pull/22310)、[#17167](https://github.com/can1357/oh-my-pi/pull/17167) 中仍适用的改动。规则与测试清单见 `ops/patches.json`。

候选构建或回归测试失败后，Bot 在独立任务中读取日志片段、相关源码和上一轮修改，最多修复两轮。每轮都在新运行器重建并复测。修复只能涉及同一补丁登记的源码，最多三个文件、累计差异 120 行。无法定位、模型拒绝、无法同时应用于补丁分支与候选、两轮仍失败时停止。`failure-*` 日志保留 7 天，`proposal-*` 诊断和差异保留 14 天。

修复通过后，由 GitHub Actions 在本仓库从 `bot/repair/*` 向对应的 `patch/*` 创建 PR。维护者审查后建议使用 Squash and merge。下一次同步重新集成和测试。Bot 不批准、不合并 PR，构建失败产生的修复须经 PR 审核。手动运行日常集成并勾选 `trial` 可用 Rex 源码演练两轮编译修复，演练禁用提单与发布。

### 发布

在 `dist` 上手动运行 OMPX release，选择 `nightly` 构建并发布五个平台的版本，`promote` 将已签名版本晋升为 Stable，`restore-nightly` 或 `restore-stable` 恢复渠道。后三项填写不含 `v` 的版本号。恢复渠道不会强制客户端降级。

沿用 [MIT 许可](LICENSE)，保留上游作者的版权声明。
