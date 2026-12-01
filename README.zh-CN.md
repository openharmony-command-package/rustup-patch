# Rustup OHOS 适配补丁

[English](README.md) | 简体中文

以 **rustup 1.29.2** 为基线的 OpenHarmony 原生适配仓库，支持 `arm64`、`armv7a` 和 `x86_64`。官方源码提交、补丁、OpenHarmony SDK 和测试系统版本记录在 [manifest.json](manifest.json)。

## 仓库新增能力

- **OHOS 主机识别**：正确识别 `aarch64-unknown-linux-ohos`、`armv7-unknown-linux-ohos` 和 `x86_64-unknown-linux-ohos` 主机。
- **安装、组件与自更新的 ELF 自签名**：
  - 安装、组件事务及自更新在执行新 ELF 前调用 `BINARY_SIGN_TOOL`（默认为 `binary-sign-tool`）进行自签名；签名失败会中止操作并回滚或保留原有文件。
  - 在 `$RUSTUP_HOME/ohos-linker-v1/` 中维护独立于具体 Rust 工具链的签名代理（链接到 `rustup` 自身）。通过 `rustup` 运行的官方或自建 Rust 工具链无需内含 `ohos-linker`、`cc` 或私有 SDK；rustc / Cargo 生成的程序、共享库、构建脚本、过程宏、测试、doctest 及 `cargo install` 的最终文件在真实链接成功后自动自签名，签名失败会中止构建并清理新输出。
- **Rustls 与 OHOS 证书目录**：构建采用 Rustls 与静态 AWS-LC 后端；未显式设置 `SSL_CERT_FILE` / `SSL_CERT_DIR` 时使用 OHOS 系统证书目录 `/etc/security/certificates`，同时为 Cargo 等工具链子进程设置该系统证书目录。
- **空 `passwd` 主目录判断**：兼容无标准 `/etc/passwd` 条目的 OHOS 运行环境。

| 目标架构 | Rustup 主机三元组 | OHOS 动态链接器 |
|---|---|---|
| `arm64` | `aarch64-unknown-linux-ohos` | `/lib/ld-musl-aarch64.so.1` |
| `armv7a` | `armv7-unknown-linux-ohos` | `/lib/ld-musl-arm.so.1` |
| `x86_64` | `x86_64-unknown-linux-ohos` | `/lib/ld-musl-x86_64.so.1` |

补丁（[patches/rustup-ohos-1.29.2.patch](patches/rustup-ohos-1.29.2.patch)）可干净应用到官方固定提交 `d8c92c6765f85625b20482e165066bf1e98e7297`。本地构建产物 `dist/` 与工作目录 `.work/` 已通过 `.gitignore` 排除。

## 在 OpenHarmony 设备上安装与使用

在设备上解压对应架构的归档包（`rustup-1.29.2-openharmony-<arch>.tar.gz`），准备同架构的 OpenHarmony `binary-sign-tool`，并设置可写的 `HOME`、`CARGO_HOME`、`RUSTUP_HOME` 和 `TMPDIR` 后执行安装：

```sh
export HOME=/data/local/tmp/rust-home
export CARGO_HOME="$HOME/.cargo"
export RUSTUP_HOME="$HOME/.rustup"
export TMPDIR="$HOME/tmp"
export BINARY_SIGN_TOOL=/data/local/tmp/binary-sign-tool
mkdir -p "$HOME" "$TMPDIR"

sh rustup-1.29.2-openharmony-arm64/install-ohos.sh \
  -y --no-modify-path --default-toolchain none
export PATH="$CARGO_HOME/bin:$PATH"
rustup show
```

### 工具链安装与链接说明

- **配合官方或未扩充工具链使用**：`rustup target add` 只安装目标标准库，真实链接器和系统库仍需由 OHOS SDK 提供。
- **链接器保留与选择**：Cargo 的 `[target.<triple>].linker`、rustc 的 `-C linker=...` 会被保留；也可以设置 `RUSTUP_OHOS_LINKER=/path/to/ohos-clang-wrapper`，未配置时使用 `PATH` 中的 `cc`。代理保持原链接器的文件名和参数，支持 Clang/`cc` 和直接调用 `rust-lld` 的方式。包含 C/C++ 源码的 crate 还需设置对应的 `CC`、`CXX` 和 `AR`。
- **Cargo 包装集成**：Cargo 会直接调用真实编译器，因此本补丁同时设置 rustup 自带的 `RUSTC_WRAPPER` 和 `RUSTDOC` 代理，保留用户配置的编译器/工作区包装器及 `rustdoc`。编译器详细版本输出（`rustc -Vv`）附带签名策略标记（`rustup-ohos-signing: ...`），使之前的未签名 Cargo 缓存重新构建。实现、安装顺序和适用范围见 [自动签名说明](docs/AUTO-SIGNING.zh-CN.md)。
- **配合离线工具链分发（`rust-patch`）**：完整的 OHOS 工具链分发由配套 `rust-patch` 仓库生成。将其 `rust-dist-1.99.1` 目录放到设备上，运行 `sh /path/to/rust-dist-1.99.1/configure-mirror.sh`，设置其输出的两个分发环境变量（`RUSTUP_DIST_SERVER`、`RUSTUP_UPDATE_ROOT`），然后安装并启用默认工具链：

  ```sh
  rustup toolchain install stable --profile complete --no-self-update
  rustup default stable
  ```

  组件安装会校验归档 SHA-256；安装和自更新在执行新 ELF 前调用设备签名工具，签名失败会使对应操作失败。

## 构建、文档与验证说明

- **构建与打包**：从源码构建 `rustup`、打包 `dist/`、刷新补丁以及 QEMU 验证说明见 [构建指南](docs/BUILD.zh-CN.md)。
- **自动签名设计**：见 [自动签名说明](docs/AUTO-SIGNING.zh-CN.md)。
- **验证报告**：设备运行证据与结构化结果见 [验证报告](docs/VALIDATION.zh-CN.md) 与 [verification.json](docs/test-results/verification.json)；跨仓库联合测试的完整复现步骤见配套 `rust-patch` 仓库的 `docs/TESTING.md`。
- **贡献与第三方声明**：见 [贡献指南](CONTRIBUTING.zh-CN.md) 与 [第三方声明](THIRD-PARTY-NOTICES.md)。
