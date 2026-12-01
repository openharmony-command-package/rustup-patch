# 贡献与维护说明

[English](CONTRIBUTING.md) | 简体中文

使用说明见 [README](README.zh-CN.md)，源码准备、构建、补丁维护与 QEMU 测试流程见 [构建指南](docs/BUILD.zh-CN.md)。

## 仓库目录结构

| 路径 | 内容 |
|---|---|
| `manifest.json` | 固定的上游 rustup 提交、OpenHarmony SDK、目标三元组与 QEMU 镜像校验值 |
| `patches/` | 可复用的 `rustup-ohos-1.29.3.patch` 及其 SHA-256 校验文件 |
| `runtime/` | 打包进发布归档的设备端安装入口脚本（`install-ohos.sh`） |
| `scripts/` | 构建、打包、C/C++ 包装、补丁应用校验与 QEMU 验证脚本 |
| `docs/` | 中英文说明文档、工具版本、上游发布快照、构建日志、测试夹具与设备验证报告 |
| `.work/`、`dist/`、`artifacts/` | 本地生成数据与发布归档，已由 Git 忽略 |

## 修改补丁

1. 运行 `python3 scripts/manage.py prepare` 检出固定上游提交并应用 `patches/rustup-ohos-1.29.3.patch`。
2. 在 `.work/upstream/rustup/` 中修改源码。
3. 重新导出二进制补丁并更新校验文件：
   ```sh
   git -C .work/upstream/rustup diff --binary > patches/rustup-ohos-1.29.3.patch
   (cd patches && shasum -a 256 rustup-ohos-1.29.3.patch > rustup-ohos-1.29.3.patch.sha256)
   ```
   如上游基线、SDK 或 QEMU 版本变更，同步更新 [manifest.json](manifest.json)。
4. 运行 `python3 scripts/check-patch.py` 检查在干净上游检出上的可重放性。
5. 重新构建、打包并执行设备验证，使 `docs/test-results/` 中的报告匹配新的 `patch_sha256` 与归档哈希。

## 保留验证溯源

- 除非同步重新完成构建与全量测试，否则不要单独修改 `patches/rustup-ohos-1.29.3.patch`、`runtime/install-ohos.sh`、`manifest.json`、`scripts/test-stock-toolchain.py`，以及 `docs/test-results/`、`docs/build-logs.*`、`docs/test-fixtures.*` 中的任何已验证记录。
- `scripts/verify-release.py --require-tests` 会严格校验补丁、产物 ELF、发布归档、测试夹具、测试脚本和验证报告之间的 SHA-256 一致性。
- 不要将 `.work/`、`dist/` 或 `artifacts/` 提交到 Git；二进制发布归档应通过发布附件单独分发。
- 请同步维护英文和简体中文文档（`README*.md`、`CONTRIBUTING*.md`、`docs/BUILD*.md`、`docs/AUTO-SIGNING*.md`、`docs/VALIDATION*.md`）。
