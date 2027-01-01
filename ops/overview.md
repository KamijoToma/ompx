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

临时构建故障可以单独重跑失败的作业。下游会复用同一次工作流中生成的候选包和诊断结果。如果产物已经过期，或补丁分支已更新，请重新发起完整集成。

保护 `maintenance`、`dist` 和 `main`，限制 `ompx-release`、`ompx-maintenance` 和 `ompx-publisher` 环境只允许 `dist` 部署。`ompx-publisher` 的 `OMPX_PUBLISH_SSH_KEY` 专供验证后的原子推送，以便同步官方工作流文件。轮换部署密钥时同步更新 `ops/sync.yml` 中的公钥指纹。仅在发布环境设置 `OMPX_RELEASE_PRIVATE_KEY`。完成签名和权限验证后设置仓库变量 `OMPX_NIGHTLY=enabled`。

### 自主修复与验证

补丁冲突和构建失败由 OMP CLI 在独立的临时 Linux 容器中处理。Agent 可读取任意文件类型，使用原生搜索、编辑、Bash、本地 Git、语言服务和测试工具。容器不挂载宿主机 Docker 接口，没有外网或推送凭据。预装依赖由独立容器按锁文件获取，不执行安装脚本。

维护环境配置 HTTPS 地址 `OMPX_MAGPIE_URL` 和密钥 `OMPX_MAGPIE_KEY`。模型请求通过只允许当前模型的本地代理发送。每次冲突最多尝试三次，先由 Kimi K3.2 Flash 处理和纠错，再由 GLM-5.3-Flash 接管。每次使用干净副本，单次上限 30 分钟。模型可以在副本中自由操作，只有受版本控制的文件差异会被提取。工作流、测试和敏感文件受保护。源码修改另由 GLM 复核。

已登记的测试文件出现冲突时，集成器可直接合并双方在 `it.each` 或 `test.each` 同一位置追加的字符串或标识符用例。涉及替换、删除或修改断言的冲突需人工处理。模型无权修改测试文件。

包元数据按字段自动合并，保留上游版本、依赖及脚本，只有品牌字段归下游。模型目录按合并的 KDL 自动生成，核对输入和独立构建结果。这两类冲突在定时同步时不需要模型在线。手动同步遇到单独的包元数据冲突时，还会用真实 OMP 编辑结果对照字段规则。演练失败会在 Actions 中警告。模型网关限流后，代理至少冷却 60 秒，每次会话连续两次限流就停止向网关转发。

审核和测试通过后，发布任务以原子事务更新分支并创建快照。可在 `source-repairs-*` 中检查冲突修复，`integration-*` 保存候选。

独立构建失败时，Kimi 依据日志修复，GLM 可独立接管。每次复测在新运行器执行。通过的构建修复向相应补丁分支提交 PR，人工审核后在下一次同步中重新集成。未完成的自动集成会创建或更新同一条维护 Issue。手动勾选 `trial` 可演练故障，演练不推送、不提单。

`patch/rex-fork`、`patch/stream-recovery`、`patch/proxy-models` 分别跟踪上游 [#21865](https://github.com/can1357/oh-my-pi/pull/21865)、[#22310](https://github.com/can1357/oh-my-pi/pull/22310)、[#17167](https://github.com/can1357/oh-my-pi/pull/17167)。补丁意图和测试清单见 `ops/patches.json`。

### 发布

在 `dist` 上手动运行 OMPX release，选择 `nightly` 构建并发布五个平台的版本，`promote` 将已签名版本晋升为 Stable，`restore-nightly` 或 `restore-stable` 恢复渠道。后三项填写不含 `v` 的版本号。恢复渠道不会强制客户端降级。

沿用 [MIT 许可](LICENSE)，保留上游作者的版权声明。
