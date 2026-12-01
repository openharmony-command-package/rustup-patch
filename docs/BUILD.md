# Build and Validate Rustup for OpenHarmony

English | [简体中文](BUILD.zh-CN.md) | [Usage](../README.md)

This guide covers building the patched **rustup 1.29.3** binaries from source, maintaining the patch, and running local verification and native QEMU checks. For on-device installation and usage, see [README](../README.md).

## Prerequisites

- **Host Rust**: Toolchain `1.99.1` with the three OpenHarmony targets installed (`--profile minimal`):
  ```sh
  rustup toolchain install 1.99.1 --profile minimal \
    --target aarch64-unknown-linux-ohos \
    --target armv7-unknown-linux-ohos \
    --target x86_64-unknown-linux-ohos --no-self-update
  ```
- **OpenHarmony Native SDK**: Version `26.0.0.105` (API 26), matching `sdk.metadata_sha256` in [manifest.json](../manifest.json). Set `OHOS_NDK_HOME` to either the `openharmony` or `native` directory (defaults to `/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/native`).
- **Host LLVM & build tools**: LLVM 21 (`OHOS_HOST_LLVM`, defaulting to `/opt/homebrew/opt/llvm`), Python 3.11+, Git, and `sh` (with `cmake`/`ninja`/`perl` if rebuilding external test OpenSSL fixtures).
- **Network access**: Needed on the first `prepare` run to clone the pinned upstream commit (`edbc831cec44dc2858a4a4dce768c74361d027dc`) from `https://github.com/rust-lang/rustup.git`.

## 1. Prepare source, build, and package

```sh
python3 scripts/manage.py prepare
python3 scripts/manage.py build --arch all --jobs 6
python3 scripts/manage.py package --arch all
```

Supported `--arch` values are `arm64`, `armv7a`, `x86_64`, or `all`.

### Output layout

- `.work/upstream/rustup/`: Cloned upstream checkout with [patches/rustup-ohos-1.29.3.patch](../patches/rustup-ohos-1.29.3.patch) applied.
- `.work/build/`: Cargo target output (`rustup-init` with `CARGO_PROFILE_RELEASE_STRIP=symbols`), per-arch build logs (`.work/build-<arch>.log`), and metadata (`.work/build-<arch>.json`).
- `.work/products/rustup-1.29.3-openharmony-<arch>/`: Staged package directory containing:
  - `bin/rustup-init` and symlink `bin/rustup -> rustup-init`
  - `install-ohos.sh` (from `runtime/install-ohos.sh`) and `rustup-init.sh`
  - `LICENSE-APACHE`, `LICENSE-MIT`, and `BUILD-INFO.json`
- `dist/`: Packaged `rustup-1.29.3-openharmony-<arch>.tar.gz` archives and `.sha256` files.

Both `.work/` and `dist/` are local build outputs ignored by Git.

## 2. Verify patch application and packaged archives

Check that the working tree matches the pinned patch and verify clean-checkout replay:

```sh
python3 scripts/manage.py check
python3 scripts/check-patch.py
```

Verify packaged ELF architectures (`aarch64`/`arm`/`x86_64`), dynamic linkers, absence of `GLIBC_` / dynamic `libssl.so` / `libcrypto.so`, archive member checksums, and `.sha256` sidecars:

```sh
python3 scripts/verify-release.py
```

Add `--require-tests` to also require matching SHA-256 provenance across all native QEMU reports in `docs/test-results/` and the companion `rust-patch` mirror manifest (`../rust-patch/dist/rust-dist-1.99.1/MIRROR-INFO.json`):

```sh
python3 scripts/verify-release.py --require-tests
```

## 3. Refresh the patch

1. Run `python3 scripts/manage.py prepare`.
2. Make changes in `.work/upstream/rustup/`.
3. Export the binary patch and refresh its checksum:
   ```sh
   git -C .work/upstream/rustup diff --binary > patches/rustup-ohos-1.29.3.patch
   (cd patches && shasum -a 256 rustup-ohos-1.29.3.patch > rustup-ohos-1.29.3.patch.sha256)
   ```
4. Replay-check, rebuild, repackage, and rerun validation:
   ```sh
   python3 scripts/check-patch.py
   python3 scripts/manage.py build --arch all --jobs 6
   python3 scripts/manage.py package --arch all
   python3 scripts/verify-release.py
   ```

## 4. Native QEMU validation

Full-system OpenHarmony QEMU images (`ohos-qemu`), HDC, `e2fsprogs`, and native `binary-sign-tool` binaries are required for device validation. The following test and fixture scripts expect a sibling `../rust-patch` checkout providing `.work/qemu`, `tests/fixture`, `.work/tls-fixture`, and `dist/rust-dist-1.99.1`:

- **Core rustup suites**: `scripts/test-qemu.py`, `scripts/test-self-update.py`, `scripts/test-tls.py`, `scripts/test-toolchain.py`, `scripts/test-file-mirror.py`
- **Toolchain-independent proxy & fixture suites**: `scripts/build-test-openssl.py`, `scripts/build-test-sdk.py`, `scripts/prepare-plain-mirror.py`, `scripts/test-stock-toolchain.py`

See [AUTO-SIGNING.md](AUTO-SIGNING.md) for proxy behavior and [VALIDATION.md](VALIDATION.md) for the recorded test matrix and results; end-to-end QEMU orchestration instructions are documented in the companion `rust-patch` repository (`docs/TESTING.md`).
