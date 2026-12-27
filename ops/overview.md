# OMP-X

OMP-X 是 [Oh My Pi](https://github.com/can1357/oh-my-pi) 的独立下游发行版。使用 `ompx`，默认将用户数据保存在 `~/.ompx` 或对应的 XDG 目录，兼容项目中的 `.omp`。请只在可信项目中启用扩展。

[反馈问题](https://github.com/KamijoToma/ompx/issues) · [发行版本](https://github.com/KamijoToma/ompx/releases) · [当前补丁](ops/patches.lock.json) · [上游使用说明](https://github.com/can1357/oh-my-pi/blob/main/README.zh-CN.md)

## 使用

从可信的 `dist` 检出目录运行安装器。首个签名版本发布后，Linux x64 用户可运行 `bash scripts/install.sh --nightly`。Stable 发布后省略选项即可。需要 Bash、jq、OpenSSL、sha256sum 和 curl。私有仓库还需要已登录的 GitHub CLI。安装器只管理 `~/.local/bin/ompx`，卸载用 `bash scripts/install.sh --uninstall`，保留用户数据。

- `ompx config import-omp` 在首次配置前导入官方默认配置中的模型角色、主题名和思考偏好。不会复制凭据、会话或上报授权。
- `ompx update --check` 检查当前渠道。`ompx update --nightly` 和 `ompx update --stable` 切换渠道。私有仓库更新需要仅可读取本仓库内容的 `OMPX_RELEASE_TOKEN`，只在更新命令的环境中提供。
- `ompx update --rollback` 恢复上一个已备份的二进制并关闭自动更新。
- 自动问题报告默认关闭。请勿将密钥和未脱敏的会话内容贴到 Issues。

## 维护

`main` 镜像上游。基于 `main` 创建线性的 `patch/<id>` 功能分支。在 `maintenance` 的 `ops/patches.json` 中登记意图、依赖、允许自动修复的文件和行为测试。所有登记的补丁都是必选项，依赖决定集成顺序。每个分支只包含自己的改动。

`dist` 只接收验证后的候选快照。每日北京时间 04:17 执行集成，失败时查看 Actions 日志，在对应补丁分支解决冲突，再手动运行 OMP-X daily integration。成功重写的旧补丁保留在 `snapshot/<dist SHA>/<id>`。不要直接修改 `dist` 中复制的维护文件。

保护 `maintenance`、`dist` 和 `main`，限制 `ompx-release` 和 `ompx-maintenance` 环境只允许 `dist` 部署。仅在发布环境设置 `OMPX_RELEASE_PRIVATE_KEY`。在维护环境配置 `OMP_MODEL` 和对应的 `OMPX_BOT_OPENAI_KEY` 或 `OMPX_BOT_ANTHROPIC_KEY` 后，OMP CLI 可处理白名单冲突。未配置时仍可无冲突同步。完成签名和权限验证后设置仓库变量 `OMPX_NIGHTLY=enabled`。

在 `dist` 上手动运行 OMP-X Linux release，选择 `nightly` 首发，`promote` 将已签名版本晋升为 Stable，`restore-nightly` 或 `restore-stable` 恢复渠道。后三项填写不含 `v` 的版本号。恢复渠道不会强制客户端降级。

沿用 [MIT 许可](LICENSE)，保留上游作者的版权声明。
