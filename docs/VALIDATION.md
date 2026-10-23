Rust 1.99.1 / Rustup 1.29.2 的 OpenHarmony 三架构适配已完成原生 QEMU 验证。最新稳定版本在 2026-10-24 再次通过官方发布清单核对，记录于 `latest-releases.json`。SDK 为 26.0.0.105 / API 26。

| 架构 | Rust / Cargo 原生运行 | 生成及最终安装文件的自签名 | Rustup 完整互操作 |
| --- | --- | --- | --- |
| arm64 | [通过](../../rust-patch/docs/test-results/arm64-native.json) | [12 个 ELF 通过](../../rust-patch/docs/test-results/arm64-signing.json) | [通过](../../rustup-patch/docs/test-results/arm64-toolchain.json) |
| armv7a | [通过](../../rust-patch/docs/test-results/armv7a-native.json) | [12 个 ELF 通过](../../rust-patch/docs/test-results/armv7a-signing.json) | [通过](../../rustup-patch/docs/test-results/armv7a-toolchain.json) |
| x86_64 | [通过](../../rust-patch/docs/test-results/x86_64-native.json) | [12 个 ELF 通过](../../rust-patch/docs/test-results/x86_64-signing.json) | [通过](../../rustup-patch/docs/test-results/x86_64-toolchain.json) |

Rust 测试包括每架构 9 项运行库/ABI 检查、2038 年后的文件时间、线程、进程、网络、动态标准库、覆盖率、Cargo build script、过程宏、单元测试、doctest、Clippy、rustfmt、HTML 文档和 rust-analyzer 解析。Cargo 的 crates.io HTTPS 查询完成了证书验证。

签名专项检查直接解析 ELF 的 `.codesign` 段及 self-sign 标记，覆盖 rustc 程序、共享库、Cargo 构建脚本、过程宏、测试程序、debug 和去符号 release 两种 `cargo install` 的最终文件。生成和安装的程序均实际执行。签名工具失败或缺失不会留下未签名输出，失败的强制安装保留原有程序。用户 PATH 中放置的其他 `cc` 不会抢先绕过默认签名链接器。

Rustup 覆盖真实分发的安装、默认/版本化/自定义工具链、目录覆盖、三架构标准库、组件增删与签名失败回滚、更新和独立 HOME 中的自卸载。另有三架构的官方 HTTPS 更新检查、签名失败保护和真实自替换测试。自替换清单使用 `1.29.2+ohos-fixture` 标记，载荷为本次编译的真实 rustup 1.29.2。TLS 测试先拒绝未知根签发的非 CA 叶证书，再验证显式信任根后成功；Cargo 同样验证了默认系统证书和显式证书配置。

ARM64 还完成了包含标准库源码和过程宏的 rust-analyzer 项目分析，以及通过 `file://` 分发进行默认 stable 安装、原生编译执行和卸载。完整分发的文件、manifest、安装包结构及工具身份通过 `mirror-verification.json` 验证。

运行环境为固定 SHA-256 的完整 OHOS QEMU 系统，ARM64 使用 HVF，ARMv7 / x86_64 使用 TCG。后两架构使用停止图形服务的私有 POSIX 配置，变更记录在 `../../rust-patch/docs/test-results/qemu-profiles/`，内核及系统库保持镜像版本。无图形配置的外网请求通过 CONNECT 隧道传输，TLS 在目标程序内验证。复现步骤见 `../../rust-patch/docs/TESTING.md`。

源码提交、补丁、SDK、最终归档、原生 ELF、签名样本和日志都有 SHA-256 关联记录。Rust 上游源码保持固定提交且无修改，Rustup 补丁通过干净检出的应用检查；构建日志归档在 `build-logs.tar.gz`。产物初始部署需要按 README 配置设备签名工具；之后默认安装与原生链接流程自动自签名。包含 C/C++ 源码的 crate 需要配置对应 OHOS C/C++ 编译器，自定义链接器需保留签名步骤。
