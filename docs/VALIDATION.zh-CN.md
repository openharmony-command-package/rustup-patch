# 验证报告

[English](VALIDATION.md) | 简体中文

## 当前 `rustup 1.29.3` 验证状态

当前基线为 **rustup 1.29.3**（提交 `edbc831cec44dc2858a4a4dce768c74361d027dc`），使用宿主 Rust `1.99.1` 与 OpenHarmony SDK `26.0.0.105` / API 26 完成三架构交叉编译与静态校验。上游最新稳定版本已在 `2026-12-01` 重新核对，记录于 [latest-releases.json](latest-releases.json)。

| 检查项 | `arm64` | `armv7a` | `x86_64` | 证据 |
| --- | --- | --- | --- | --- |
| 干净上游检出补丁重放 | 通过 | 通过 | 通过 | [patch-application.json](test-results/patch-application.json) |
| 三架构交叉编译与构建日志 | 通过 | 通过 | 通过 | [build-logs.tar.gz](build-logs.tar.gz) / [build-logs.json](build-logs.json) |
| ELF、动态链接器、符号与归档校验 | 通过 | 通过 | 通过 | [verification.json](test-results/verification.json) |
| 原生 QEMU 运行时矩阵 | 待复测 | 待复测 | 待复测 | 下表保留 `1.29.2` 历史全量证据（`native_tests_required: false`） |

`verify-release.py`（未附加 `--require-tests`）已核验当前 `1.29.3` 的干净补丁来源、SDK 元数据校验和、三架构 ELF 头（`aarch64`/`arm` softfp/`x86_64`）、musl 动态链接器（`/lib/ld-musl-{aarch64,arm,x86_64}.so.1`）、无 `GLIBC_` 版本符号及动态 `libssl.so` / `libcrypto.so` 依赖、归档成员哈希与 `.sha256` 侧边文件。`1.29.3` 的 QEMU 设备端运行时测试尚未重新执行。

## 历史 `rustup 1.29.2` 原生 QEMU 验证

此前基于 **Rust 1.99.1 / Rustup 1.29.2** 与 OpenHarmony SDK `26.0.0.105` / API 26 的适配已完成三架构全系统原生 QEMU 验证，相关报告作为历史证据归档在 [test-results/history/1.29.2/](test-results/history/1.29.2/verification.json)：

| 架构 | Rust / Cargo 原生运行 | 生成及最终安装文件的自签名 | Rustup 完整互操作 |
| --- | --- | --- | --- |
| `arm64` | 通过（见 `rust-patch`：`docs/test-results/arm64-native.json`） | 通过（见 `rust-patch`：`docs/test-results/arm64-signing.json`） | [通过](test-results/history/1.29.2/arm64-toolchain.json) |
| `armv7a` | 通过（见 `rust-patch`：`docs/test-results/armv7a-native.json`） | 通过（见 `rust-patch`：`docs/test-results/armv7a-signing.json`） | [通过](test-results/history/1.29.2/armv7a-toolchain.json) |
| `x86_64` | 通过（见 `rust-patch`：`docs/test-results/x86_64-native.json`） | 通过（见 `rust-patch`：`docs/test-results/x86_64-signing.json`） | [通过](test-results/history/1.29.2/x86_64-toolchain.json) |

`1.29.2` 独立签名代理的验证使用安装后不含 `bin/cc`、`bin/ohos-linker` 或 `lib/ohos-sdk` 的组件：

| 来源 | ARM64 | ARMv7 | x86_64 |
| --- | --- | --- | --- |
| 未扩充的上游源码构建组件 | [通过](test-results/history/1.29.2/arm64-stock-plain.json) | [通过](test-results/history/1.29.2/armv7a-stock-plain.json) | [通过](test-results/history/1.29.2/x86_64-stock-plain.json) |
| 官方 HTTPS 直接安装 | [通过](test-results/history/1.29.2/arm64-stock-official.json) | ARM64 主机安装该标准库并检查交叉输出签名 | ARM64 主机安装该标准库并检查交叉输出签名 |

### 历史 `1.29.2` QEMU 测试范围

- **独立代理与 Cargo 集成**：外置测试 SDK 故意不签名链接输出，原始编译器和旧 Cargo 缓存作为未签名对照。测试验证了 rustup 自带代理对真实 linker、响应文件、绝对 `RUSTC`、Cargo 配置/环境/CLI/工作区包装器、Clippy 及最终安装文件的签名；旧未签名缓存会重新构建。三架构还收集 doctest 临时 ELF 检查实际自签名，并覆盖未安装 Cargo 代理的独立 HOME。具体边界见 [自动签名说明](AUTO-SIGNING.zh-CN.md)。
- **外置测试 OpenSSL 与 `rustdoc` 覆盖**：官方 ARM64 Cargo 需要比固定测试镜像更新的 OpenSSL，测试外置构建了 3.6.3；此次官方 minimal 包没有 rustdoc，doctest 由三架构未扩充源码组件覆盖。测试 SDK/OpenSSL 不包含在 rustup 发布包中，其构建和输入校验记录在 [test-fixtures.tar.gz](test-fixtures.tar.gz)。
- **原生 Rust 与 Cargo 特性**：包括每架构 9 项运行库/ABI 检查、2038 年后的文件时间、线程、进程、网络、动态标准库、覆盖率、Cargo build script、过程宏、单元测试、doctest、Clippy、rustfmt、HTML 文档和 rust-analyzer 解析。Cargo 的 `crates.io` HTTPS 查询完成了证书验证。
- **签名强制策略**：直接解析 ELF 的 `.codesign` 段及 self-sign 标记，覆盖 rustc 程序、共享库、Cargo 构建脚本、过程宏、测试程序、debug 和去符号 release 两种 `cargo install` 的最终文件。生成和安装的程序均实际执行。签名工具失败或缺失不会留下未签名输出，失败的强制安装保留原有程序。rustup 会包装真实选中的 SDK linker；用户 PATH 中已有的 `cc` 也经过签名代理。
- **Rustup 生命周期、自更新与 TLS**：覆盖真实分发的安装、默认/版本化/自定义工具链、目录覆盖、三架构标准库、组件增删与签名失败回滚、更新和独立 HOME 中的自卸载。另有三架构的官方 HTTPS 更新检查、签名失败保护和真实自替换测试。自替换清单使用 `1.29.2+ohos-fixture` 标记，载荷为当时编译的真实 rustup 1.29.2。TLS 测试先拒绝未知根签发的非 CA 叶证书，再验证显式信任根后成功；Cargo 同样验证了默认系统证书和显式证书配置。
- **完整 `rust-analyzer` 与 `file://` 分发（ARM64）**：完成了包含标准库源码和过程宏的 rust-analyzer 项目分析，以及通过 `file://` 分发进行默认 stable 安装、原生编译执行和卸载。完整分发的文件、manifest、安装包结构及工具身份通过 `rust-patch` 的 `mirror-verification.json` 验证。

## 测试环境与溯源

QEMU 运行环境为固定 SHA-256 的完整 OHOS QEMU 系统，ARM64 使用 HVF，ARMv7 / x86_64 使用 TCG。后两架构使用停止图形服务的私有 POSIX 配置（变更记录见配套 `rust-patch` 仓库的 `docs/test-results/qemu-profiles/`），内核及系统库保持镜像版本。无图形配置的外网请求通过 CONNECT 隧道传输，TLS 在目标程序内验证。完整复现步骤见配套 `rust-patch` 仓库的 `docs/TESTING.md`。

当前 `1.29.3` 的源码提交、补丁、SDK、最终归档和构建日志通过 [verification.json](test-results/verification.json)、[patch-application.json](test-results/patch-application.json) 与 [build-logs.tar.gz](build-logs.tar.gz) 关联记录；`1.29.2` 的历史全量验证记录位于 [test-results/history/1.29.2/verification.json](test-results/history/1.29.2/verification.json)。产物初始部署需要按 [README](../README.zh-CN.md) 配置设备签名工具；之后默认安装与原生链接流程自动自签名。包含 C/C++ 源码的 crate 需要配置对应 OHOS C/C++ 编译器；通过配套 rustup 选择的自定义 linker 会被签名代理包装。直接使用独立 Rust 包时，替换其默认 linker 仍需保留签名步骤。
