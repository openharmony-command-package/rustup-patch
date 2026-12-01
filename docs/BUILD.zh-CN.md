# 构建与验证说明

[English](BUILD.md) | 简体中文 | [使用说明](../README.zh-CN.md)

本指南说明如何从源码构建适配 OpenHarmony 的 **rustup 1.29.2**、维护补丁文件以及执行本地校验与 QEMU 设备测试。设备端安装与日常使用请见 [README](../README.zh-CN.md)。

## 环境依赖

- **宿主 Rust 工具链**：安装 `1.99.1` 并附带三个 OpenHarmony 目标（`--profile minimal`）：
  ```sh
  rustup toolchain install 1.99.1 --profile minimal \
    --target aarch64-unknown-linux-ohos \
    --target armv7-unknown-linux-ohos \
    --target x86_64-unknown-linux-ohos --no-self-update
  ```
- **OpenHarmony Native SDK**：版本 `26.0.0.105`（API 26），需匹配 [manifest.json](../manifest.json) 中的 `sdk.metadata_sha256`。可通过 `OHOS_NDK_HOME` 指向 `openharmony` 或 `native` 目录（默认 `/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/native`）。
- **宿主 LLVM 与构建工具**：LLVM 21（`OHOS_HOST_LLVM`，默认 `/opt/homebrew/opt/llvm`）、Python 3.11+、Git 和 `sh`（若需构建测试用外置 OpenSSL 夹具，还需 `cmake`/`ninja`/`perl`）。
- **网络访问**：首次执行 `prepare` 时用于从 `https://github.com/rust-lang/rustup.git` 克隆固定提交 `d8c92c6765f85625b20482e165066bf1e98e7297`。

## 1. 准备源码、构建与打包

```sh
python3 scripts/manage.py prepare
python3 scripts/manage.py build --arch all --jobs 6
python3 scripts/manage.py package --arch all
```

`--arch` 支持 `arm64`、`armv7a`、`x86_64` 或 `all`。

### 产物目录结构

- `.work/upstream/rustup/`：应用了 [patches/rustup-ohos-1.29.2.patch](../patches/rustup-ohos-1.29.2.patch) 的上游源码检出。
- `.work/build/`：Cargo 构建输出（开启 `CARGO_PROFILE_RELEASE_STRIP=symbols` 的 `rustup-init`）、各架构构建日志（`.work/build-<arch>.log`）与构建元数据（`.work/build-<arch>.json`）。
- `.work/products/rustup-1.29.2-openharmony-<arch>/`：打包前的安装目录，包含：
  - `bin/rustup-init` 与软链接 `bin/rustup -> rustup-init`
  - `install-ohos.sh`（来自 `runtime/install-ohos.sh`）与 `rustup-init.sh`
  - `LICENSE-APACHE`、`LICENSE-MIT` 与 `BUILD-INFO.json`
- `dist/`：生成的 `rustup-1.29.2-openharmony-<arch>.tar.gz` 压缩包及其 `.sha256` 校验文件。

`.work/` 与 `dist/` 均属于本地生成目录，已被 `.gitignore` 忽略。

## 2. 校验补丁应用与发布归档

检查上游检出是否与固定补丁完全一致，并在干净分离工作树上验证补丁重放：

```sh
python3 scripts/manage.py check
python3 scripts/check-patch.py
```

校验输出 ELF 的架构、动态链接器、是否无 `GLIBC_` / 动态 `libssl.so` / `libcrypto.so` 依赖、归档成员哈希及 `.sha256` 侧边文件：

```sh
python3 scripts/verify-release.py
```

加上 `--require-tests` 后，还会严格核对 `docs/test-results/` 下全部原生测试报告与同级 `rust-patch` 分发清单（`../rust-patch/dist/rust-dist-1.99.1/MIRROR-INFO.json`）的 SHA-256 关联：

```sh
python3 scripts/verify-release.py --require-tests
```

## 3. 维护或刷新补丁

1. 执行 `python3 scripts/manage.py prepare`。
2. 在 `.work/upstream/rustup/` 中修改源码。
3. 重新导出补丁与校验和：
   ```sh
   git -C .work/upstream/rustup diff --binary > patches/rustup-ohos-1.29.2.patch
   (cd patches && shasum -a 256 rustup-ohos-1.29.2.patch > rustup-ohos-1.29.2.patch.sha256)
   ```
4. 验证补丁重放并重新构建、打包和校验：
   ```sh
   python3 scripts/check-patch.py
   python3 scripts/manage.py build --arch all --jobs 6
   python3 scripts/manage.py package --arch all
   python3 scripts/verify-release.py
   ```

## 4. 原生 QEMU 验证

全系统验证需要固定校验的 OpenHarmony QEMU 镜像（`ohos-qemu`）、HDC、`e2fsprogs` 与设备端可执行 `binary-sign-tool`。以下脚本默认读取同级 `../rust-patch` 仓库中的 `.work/qemu`、`tests/fixture`、`.work/tls-fixture` 与 `dist/rust-dist-1.99.1`：

- **Rustup 核心测试**：`scripts/test-qemu.py`、`scripts/test-self-update.py`、`scripts/test-tls.py`、`scripts/test-toolchain.py`、`scripts/test-file-mirror.py`
- **独立代理与测试夹具测试**：`scripts/build-test-openssl.py`、`scripts/build-test-sdk.py`、`scripts/prepare-plain-mirror.py`、`scripts/test-stock-toolchain.py`

代理实现与边界见 [自动签名说明](AUTO-SIGNING.zh-CN.md)，验证矩阵与证据记录见 [验证报告](VALIDATION.zh-CN.md)；完整的跨仓库联合测试调度步骤见配套 `rust-patch` 仓库的 `docs/TESTING.md`。
