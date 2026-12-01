# Rustup OHOS Patch

English | [简体中文](README.zh-CN.md)

Reusable patches, packaging scripts, and native validation evidence for running **rustup 1.29.2** on OpenHarmony (`arm64`, `armv7a`, and `x86_64`). Upstream Rustup commit, OpenHarmony SDK, and pinned QEMU test images are recorded in [manifest.json](manifest.json).

## What this repository adds

- **OHOS host detection**: Recognizes `aarch64-unknown-linux-ohos`, `armv7-unknown-linux-ohos`, and `x86_64-unknown-linux-ohos` hosts.
- **Automatic ELF self-signing**:
  - Signs installed executables and self-updated `rustup` binaries via `BINARY_SIGN_TOOL` (default `binary-sign-tool`) and rolls back/preserves existing files if signing fails.
  - Installs toolchain-independent compiler/linker proxies under `$RUSTUP_HOME/ohos-linker-v1/` (linked to `rustup`) so programs, shared libraries, build scripts, proc-macros, tests, doctests, and `cargo install` binaries built through `rustup` are automatically self-signed after linking.
- **Rustls + OHOS system certificates**: Built with Rustls and static AWS-LC; uses `/etc/security/certificates` as the OHOS certificate directory when `SSL_CERT_FILE` / `SSL_CERT_DIR` are unset, and propagates `SSL_CERT_DIR` to Cargo and other toolchain subprocesses.
- **Empty `passwd` home directory fallback**: Handles OHOS environments without standard `/etc/passwd` entries.

| Target | Rustup host triple | OHOS dynamic linker |
|---|---|---|
| `arm64` | `aarch64-unknown-linux-ohos` | `/lib/ld-musl-aarch64.so.1` |
| `armv7a` | `armv7-unknown-linux-ohos` | `/lib/ld-musl-arm.so.1` |
| `x86_64` | `x86_64-unknown-linux-ohos` | `/lib/ld-musl-x86_64.so.1` |

The patch ([patches/rustup-ohos-1.29.2.patch](patches/rustup-ohos-1.29.2.patch)) applies cleanly to the pinned upstream commit (`d8c92c6765f85625b20482e165066bf1e98e7297`). Local build outputs under `dist/` and `.work/` are excluded from Git.

## Quick start on OpenHarmony

Extract the archive matching your device architecture (`rustup-1.29.2-openharmony-<arch>.tar.gz`), provide a native OpenHarmony `binary-sign-tool` binary, and configure writable `HOME`, `CARGO_HOME`, `RUSTUP_HOME`, and `TMPDIR` directories:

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

### Toolchain installation and linking

- **Official or unaugmented Rust toolchains**: Toolchains installed through `rustup` do not need to bundle `ohos-linker`, `cc`, or a private SDK. Note that `rustup target add` installs target standard libraries only—the real OHOS linker and sysroot still come from the OpenHarmony SDK.
- **Selecting the real linker**: Rustup preserves Cargo's `[target.<triple>].linker` and rustc's `-C linker=...`. You can also set `RUSTUP_OHOS_LINKER=/path/to/ohos-clang-wrapper`; if unset, rustup falls back to `cc` in `PATH`. Proxies preserve the original linker filename and arguments (supporting both Clang/`cc` and direct `rust-lld`), and crates with C/C++ sources still require `CC`, `CXX`, and `AR`.
- **Cargo integration**: Cargo can invoke `rustc` and `rustdoc` directly, so this port sets rustup-managed `RUSTC_WRAPPER` and `RUSTDOC` entry points while preserving user-configured wrappers and rustdoc choices. Detailed version output (`rustc -Vv`) includes a signing-policy marker (`rustup-ohos-signing: ...`) so previously cached unsigned Cargo artifacts are rebuilt. See [Auto-Signing Details](docs/AUTO-SIGNING.md) for the full design, ordering guarantees, and boundaries.
- **Offline OHOS toolchain mirror (`rust-patch`)**: Complete native OHOS toolchains and an offline mirror (`rust-dist-1.99.1`) are produced by the companion `rust-patch` repository. Copy `rust-dist-1.99.1` onto the device, run `sh /path/to/rust-dist-1.99.1/configure-mirror.sh`, export the two printed `RUSTUP_DIST_SERVER` / `RUSTUP_UPDATE_ROOT` variables, and install `stable`:

  ```sh
  rustup toolchain install stable --profile complete --no-self-update
  rustup default stable
  ```

  Component installations verify archive checksums and self-sign extracted ELF binaries before executing them; any signing failure aborts and rolls back the installation or self-update.

## Build, documentation, and provenance

- **Build & verification**: See [Build Guide](docs/BUILD.md) for building `rustup` from source, packaging `dist/`, refreshing the patch, and running QEMU tests.
- **Auto-signing design**: See [Auto-Signing Details](docs/AUTO-SIGNING.md).
- **Validation report**: See [Validation Report](docs/VALIDATION.md) and [docs/test-results/](docs/test-results/verification.json) for native device evidence across `arm64`, `armv7a`, and `x86_64` (full multi-suite test orchestration is documented in the companion `rust-patch` repository under `docs/TESTING.md`).
- **Contributing & notices**: See [Contributing](CONTRIBUTING.md) and [Third-Party Notices](THIRD-PARTY-NOTICES.md).
