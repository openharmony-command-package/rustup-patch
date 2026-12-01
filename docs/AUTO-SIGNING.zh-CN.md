# OHOS 自动自签名说明

[English](AUTO-SIGNING.md) | 简体中文

本补丁在 OHOS 主机运行的 rustup 中提供自动自签名。签名能力随 rustup 安装、更新和卸载，适用于通过该 rustup 启动的官方或自建工具链；直接绕过 rustup 调用工具链中的绝对路径编译器不在此范围内。

## 链接器配置

`rustup target add` 安装的是目标标准库，不提供 SDK 链接器和系统库，见 [Rustup 交叉编译说明](https://rust-lang.github.io/rustup/cross-compilation.html)。因此需要分别准备真实 OHOS linker/sysroot，以及本机可执行的 `binary-sign-tool`。例如：

```sh
export BINARY_SIGN_TOOL=/data/local/tmp/binary-sign-tool
export RUSTUP_OHOS_LINKER=/path/to/ohos-clang-wrapper
rustc hello.rs -o hello
cargo install --path ./my-app
```

Cargo 也可使用常规配置，rustup 保留其选择：

```toml
[target.aarch64-unknown-linux-ohos]
linker = "/path/to/aarch64-unknown-linux-ohos-clang.sh"

[target.armv7-unknown-linux-ohos]
linker = "/path/to/armv7-unknown-linux-ohos-clang.sh"

[target.x86_64-unknown-linux-ohos]
linker = "/path/to/x86_64-unknown-linux-ohos-clang.sh"
```

SDK 的 Clang 包装脚本和 ARMv7 softfp 参数见 [官方 OHOS 平台说明](https://doc.rust-lang.org/rustc/platform-support/openharmony.html)。本补丁不会把某个 C 编译器强制放到用户 PATH 的最前面。它只包装编译器最终选中的链接器；没有显式选择时使用 `RUSTUP_OHOS_LINKER`，随后是目标 JSON 中的 linker，最后是 PATH 中的 `cc`。

## 代理机制与 Cargo 集成

运行时代理在 `$RUSTUP_HOME/ohos-linker-v1/` 中创建，链接到已安装的 rustup。链接器代理沿用真实程序的文件名，以保留 rustc 对 cc/Clang/rust-lld 的链接风格判断。编译器和链接器响应文件会被解析以识别目标、原链接器和输出文件，原链接参数继续传给真实程序。非 OHOS 目标不注入签名链接器。

Cargo 有绕过 rustup 代理直接调用 rustc/rustdoc 的优化。补丁为 Cargo 设置专用 `RUSTC_WRAPPER` 与 `RUSTDOC` 入口，覆盖真实编译器绝对路径、Clippy 工作区编译及 doctest。已有 `RUSTC_WRAPPER` 被保留为内层包装器；工作区包装器仍由 Cargo 管理。未配置 rustdoc 时，从当前选择的工具链解析真实路径，因此 `rustup run` 在没有安装 Cargo 代理的独立 HOME 中也可工作。Cargo 配置文件、环境变量和 `--config` 中的包装器及 rustdoc 选择按其优先级与相对路径规则解析。

## 签名时机与缓存失效

真实链接器成功返回后，代理对 ELF EXEC/DYN 调用 `binary-sign-tool ... -selfSign 1`。此时 Cargo 尚未执行构建脚本、加载过程宏或运行测试，也尚未把 `cargo install` 的二进制复制到安装目录。签名缺失或失败会使链接失败并删除新输出；失败的强制安装不会覆盖已有已安装程序。Cargo 复制最终文件时保留签名，release 去符号在链接阶段完成。

rustc 详细版本输出保留原版本、提交和主机字段，额外附带 `rustup-ohos-signing: <策略摘要>`。Cargo 将完整详细版本纳入构建指纹，从而在引入或改变签名策略后重新构建旧的未签名缓存，避免 `cargo install --force` 直接复用旧文件。原缓存文件可能仍留在 target 目录中，最终安装文件必须是新生成的已签名版本。

自更新替换 rustup 后，代理仍指向相同安装路径；自卸载删除整个 RUSTUP_HOME，包括这些代理。安装与更新的组件 ELF 也由 rustup 的组件事务独立签名。

## 验证边界

验证分别使用三架构未扩充的上游源码构建组件，以及 ARM64 官方源直接下载的 Rust 1.99.1。安装后确认工具链内没有 `bin/cc`、`bin/ohos-linker`、`lib/ohos-sdk`。外部测试 SDK 的链接输出故意不签名；原始编译器和旧 Cargo 缓存作为未签名对照。测试直接解析生成文件的 `.codesign` 和 self-sign 标记，并执行安装后的程序。完整证据见 `test-results/*-stock-*.json`（参见 [验证报告](VALIDATION.zh-CN.md)）。

固定 QEMU 镜像的 OpenSSL 3.0.9 不满足官方 ARM64 Cargo 对 `SSL_get0_group_name` 的要求，官方源测试使用外置 OpenSSL 3.6.3 运行库，构建脚本为 [scripts/build-test-openssl.py](../scripts/build-test-openssl.py)。此次官方 minimal 包没有可执行的 rustdoc；doctest 签名由三架构未扩充源码构建组件验证。完整配套分发包含 rustdoc 和运行依赖。测试用 SDK/OpenSSL 均不打入 rustup 产品。
