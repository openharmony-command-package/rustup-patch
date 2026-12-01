# Validation Report

English | [简体中文](VALIDATION.zh-CN.md)

## Current `rustup 1.29.3` verification

The current baseline is **rustup 1.29.3** (commit `edbc831cec44dc2858a4a4dce768c74361d027dc`), cross-compiled with host Rust `1.99.1` and OpenHarmony SDK `26.0.0.105` / API 26. Upstream stable versions were re-checked on `2026-12-01` and recorded in [latest-releases.json](latest-releases.json).

| Check | `arm64` | `armv7a` | `x86_64` | Evidence |
| --- | --- | --- | --- | --- |
| Clean-checkout patch replay | Passed | Passed | Passed | [patch-application.json](test-results/patch-application.json) |
| Release cross-build & logs | Passed | Passed | Passed | [build-logs.tar.gz](build-logs.tar.gz) / [build-logs.json](build-logs.json) |
| ELF, loader, symbols & archive verification | Passed | Passed | Passed | [verification.json](test-results/verification.json) |
| Native QEMU runtime matrix | Pending | Pending | Pending | Historical `1.29.2` matrix below (`native_tests_required: false`) |

`verify-release.py` (without `--require-tests`) verified clean-tree patch provenance, SDK metadata checksum, ELF headers (`aarch64`/`arm` softfp/`x86_64`), musl dynamic linkers (`/lib/ld-musl-{aarch64,arm,x86_64}.so.1`), absence of `GLIBC_` symbol versions or dynamic `libssl.so` / `libcrypto.so` dependencies, archive member hashes, and `.sha256` sidecars for all three `1.29.3` packages. Native QEMU re-validation against `1.29.3` has not yet been re-executed.

## Historical `rustup 1.29.2` native QEMU validation

The prior **rustup 1.29.2** port (validated alongside **Rust 1.99.1** and OpenHarmony SDK `26.0.0.105` / API 26) completed full-system QEMU validation across all three architectures. Those reports are preserved as historical evidence under [test-results/history/1.29.2/](test-results/history/1.29.2/verification.json):

| Architecture | Native Rust / Cargo | Generated & installed ELF self-signing | Full Rustup interoperability |
| --- | --- | --- | --- |
| `arm64` | Passed (in `rust-patch`: `docs/test-results/arm64-native.json`) | Passed (in `rust-patch`: `docs/test-results/arm64-signing.json`) | [Passed](test-results/history/1.29.2/arm64-toolchain.json) |
| `armv7a` | Passed (in `rust-patch`: `docs/test-results/armv7a-native.json`) | Passed (in `rust-patch`: `docs/test-results/armv7a-signing.json`) | [Passed](test-results/history/1.29.2/armv7a-toolchain.json) |
| `x86_64` | Passed (in `rust-patch`: `docs/test-results/x86_64-native.json`) | Passed (in `rust-patch`: `docs/test-results/x86_64-signing.json`) | [Passed](test-results/history/1.29.2/x86_64-toolchain.json) |

Toolchain-independent signing proxies were validated on `1.29.2` using installed components that contain no `bin/cc`, `bin/ohos-linker`, or `lib/ohos-sdk`:

| Source | `arm64` | `armv7a` | `x86_64` |
| --- | --- | --- | --- |
| Unaugmented upstream-source components | [Passed](test-results/history/1.29.2/arm64-stock-plain.json) | [Passed](test-results/history/1.29.2/armv7a-stock-plain.json) | [Passed](test-results/history/1.29.2/x86_64-stock-plain.json) |
| Official HTTPS direct install | [Passed](test-results/history/1.29.2/arm64-stock-official.json) | Target stdlib installed on ARM64 host and cross-compiled outputs verified signed | Target stdlib installed on ARM64 host and cross-compiled outputs verified signed |

### Scope covered in historical `1.29.2` QEMU runs

- **Independent proxy & Cargo integration**: The external test SDK intentionally leaves linked outputs unsigned, while direct compiler calls and older Cargo caches serve as unsigned controls. Tests verified that rustup-managed proxies sign real linkers, response files, absolute `RUSTC`, Cargo config/env/CLI/workspace wrappers, Clippy, and final `cargo install` binaries; pre-policy unsigned caches are rebuilt. All three architectures collected temporary doctest ELFs to verify real self-signing, and covered isolated `HOME` directories without Cargo proxies. See [Auto-Signing Details](AUTO-SIGNING.md) for boundaries.
- **External test OpenSSL & `rustdoc` coverage**: Official ARM64 Cargo required a newer OpenSSL than the pinned test image, so an external OpenSSL 3.6.3 library was built for testing. Because the official `minimal` distribution lacked `rustdoc`, doctest signing was covered across all three architectures via the unaugmented source-built components. Neither the test SDK nor test OpenSSL is packaged into `rustup` distributions; their builds and input hashes are archived in [test-fixtures.tar.gz](test-fixtures.tar.gz).
- **Native Rust & Cargo features**: Nine runtime/ABI checks per architecture, post-2038 file timestamps, threads, processes, networking, dynamic stdlib, coverage, Cargo build scripts, proc-macros, unit tests, doctests, Clippy, `rustfmt`, HTML docs, and `rust-analyzer` parsing. Cargo `crates.io` HTTPS queries passed certificate validation.
- **Self-signing enforcement**: Checks directly parsed ELF `.codesign` sections and self-sign flags across `rustc` binaries, shared libraries, Cargo build scripts, proc-macros, test executables, and both debug and symbol-stripped release `cargo install` outputs. Generated and installed binaries were executed directly. Missing or failing signers left no unsigned outputs, and failed forced installs preserved existing installed binaries. Rustup wrapped the real selected SDK linker, and an existing `cc` in `PATH` also passed through the signing proxy.
- **Rustup lifecycle, self-update & TLS**: Covered real distribution installs, default/versioned/custom toolchains, directory overrides, all three OHOS std targets, component add/remove with signing-failure rollback, updates, and isolated self-uninstall. Official HTTPS update checks, signing-failure preservation, and real self-replacement (`1.29.2+ohos-fixture` manifest carrying the compiled `rustup 1.29.2` binary) ran across all three architectures. TLS tests confirmed rejection of a non-CA leaf signed by an unknown root and acceptance after trusting the explicit root; Cargo likewise verified both default system CAs and explicit CA configuration.
- **Full `rust-analyzer` & `file://` mirror (ARM64)**: Covered full `rust-analyzer` workspace analysis including stdlib source and proc-macros, as well as `file://` mirror installation of default `stable`, native compile/run, and self-uninstall. Distribution files, manifests, archive layout, and tool identities were verified by `mirror-verification.json` in `rust-patch`.

## Test environment and provenance

QEMU tests ran on SHA-256-pinned full OpenHarmony QEMU systems using HVF on `arm64` and TCG on `armv7a` / `x86_64`. The latter two architectures used a private POSIX profile stopping graphical services (recorded in companion `rust-patch` under `docs/test-results/qemu-profiles/`), keeping kernel and system libraries identical to the pinned image. External network requests under the headless profile used a host CONNECT tunnel with TLS verified inside the guest binary. End-to-end orchestration steps are documented in companion `rust-patch` (`docs/TESTING.md`).

Source commits, patches, SDK metadata, final archives, and logs are cross-linked by SHA-256 in [test-results/verification.json](test-results/verification.json) and [test-results/patch-application.json](test-results/patch-application.json) (and historically for `1.29.2` in [test-results/history/1.29.2/verification.json](test-results/history/1.29.2/verification.json)). Initial deployment requires configuring the device signing tool per the [README](../README.md); subsequent default installs and native links self-sign automatically. Crates containing C/C++ code still require configuring matching OHOS C/C++ compilers, and custom linkers selected through the patched `rustup` are wrapped by the signing proxy. When using a standalone Rust package directly without `rustup`, replacing its default linker still requires preserving the signing step.
