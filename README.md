rustup 1.29.2 的 OpenHarmony 原生适配仓库，支持 arm64、armv7a、x86_64。官方源码提交、补丁、SDK 和测试系统版本记录在 `manifest.json`。补丁修正 OHOS 主机识别、安装与自更新的 ELF 签名、证书目录、空 passwd 主目录判断，并提供独立于 Rust 工具链的编译和签名代理。

在 OHOS 上，rustup 将签名代理保存在 `$RUSTUP_HOME/ohos-linker-v1/`，代理链接到 rustup 自己。通过 rustup 安装的官方或自建 Rust 工具链不需要包含 `ohos-linker`、`cc` 或私有 SDK。rustc / Cargo 生成的程序、共享库、构建脚本、过程宏、测试及 `cargo install` 的最终文件在真实链接成功后自动自签名；签名失败会中止构建并清理新输出。

`rustup target add` 只安装目标标准库，真实链接器和系统库仍需由 OHOS SDK 提供。Cargo 的 `[target.<triple>].linker`、rustc 的 `-C linker=...` 会被保留；也可以设置 `RUSTUP_OHOS_LINKER=/path/to/ohos-clang-wrapper`，未配置时使用 PATH 中的 `cc`。代理保持原链接器的文件名和参数，支持 Clang/cc 和直接调用 rust-lld 的方式。包含 C/C++ 源码的 crate 还需设置对应的 `CC`、`CXX` 和 `AR`。

Cargo 会直接调用真实编译器，因此本补丁同时设置 rustup 自带的 `RUSTC_WRAPPER` 和 rustdoc 代理，保留用户配置的编译器/工作区包装器及 rustdoc。编译器详细版本输出附带签名策略标记，使之前的未签名 Cargo 缓存重新构建。实现、安装顺序和适用范围见 [自动签名说明](docs/AUTO-SIGNING.md)。

构建使用宿主 Rust 1.99.1、OpenHarmony SDK 26.0.0.105 和 LLVM 21：

```sh
rustup toolchain install 1.99.1 --profile minimal \
  --target aarch64-unknown-linux-ohos \
  --target armv7-unknown-linux-ohos \
  --target x86_64-unknown-linux-ohos --no-self-update
python3 scripts/manage.py prepare
python3 scripts/manage.py build --arch all --jobs 6
python3 scripts/manage.py package --arch all
```

产物位于 `dist/`。在设备上解压对应架构的包，准备同架构 OpenHarmony `binary-sign-tool`，设置可写的 `HOME`、`CARGO_HOME`、`RUSTUP_HOME` 和 `TMPDIR` 后安装：

```sh
export HOME=/data/local/tmp/rust-home
export CARGO_HOME="$HOME/.cargo" RUSTUP_HOME="$HOME/.rustup" TMPDIR="$HOME/tmp"
export BINARY_SIGN_TOOL=/data/local/tmp/binary-sign-tool
mkdir -p "$HOME" "$TMPDIR"
sh rustup-1.29.2-openharmony-arm64/install-ohos.sh \
  -y --no-modify-path --default-toolchain none
export PATH="$CARGO_HOME/bin:$PATH"
rustup show
```

完整的 OHOS 工具链分发由同级 `../rust-patch` 生成。将它的 `rust-dist-1.99.1` 目录放到设备上，运行 `sh /path/rust-dist-1.99.1/configure-mirror.sh`，设置其输出的两个分发环境变量，然后执行 `rustup toolchain install stable --profile complete --no-self-update`、`rustup default stable`。组件安装会校验归档内容；安装和自更新在执行新 ELF 前调用设备签名工具，签名失败会使安装操作失败。

`patches/rustup-ohos-1.29.2.patch` 可应用到官方固定提交。构建采用 Rustls 与静态 AWS-LC 后端；平台证书来自 OHOS 证书目录，支持显式 `SSL_CERT_FILE` / `SSL_CERT_DIR`。在未显式配置证书时，rustup 也为 Cargo 等工具链子进程设置 OHOS 系统证书目录。测试覆盖原生安装、主机识别、代理文件、自更新签名失败保护、自替换和 HTTPS 信任校验。设备运行证据位于 `docs/test-results/`；完整复现步骤见 `../rust-patch/docs/TESTING.md`。
