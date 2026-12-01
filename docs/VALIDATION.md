# Validation Report

English | [简体中文](VALIDATION.zh-CN.md)

The OpenHarmony three-architecture port of **Rust 1.99.1 / Rustup 1.29.2** has completed native QEMU validation. The latest stable upstream releases were re-checked on 2026-10-24 against the official release manifests and recorded in [latest-releases.json](latest-releases.json). Validation uses OpenHarmony SDK `26.0.0.105` / API 26.

## Validation matrix

| Architecture | Native Rust / Cargo | Generated & installed ELF self-signing | Full Rustup interoperability |
| --- | --- | --- | --- |
| `arm64` | Passed (in `rust-patch`: `docs/test-results/arm64-native.json`) | Passed (in `rust-patch`: `docs/test-results/arm64-signing.json`) | [Passed](test-results/arm64-toolchain.json) |
| `armv7a` | Passed (in `rust-patch`: `docs/test-results/armv7a-native.json`) | Passed (in `rust-patch`: `docs/test-results/armv7a-signing.json`) | [Passed](test-results/armv7a-toolchain.json) |
| `x86_64` | Passed (in `rust-patch`: `docs/test-results/x86_64-native.json`) | Passed (in `rust-patch`: `docs/test-results/x86_64-signing.json`) | [Passed](test-results/x86_64-toolchain.json) |

Toolchain-independent signing proxies were validated using installed components that contain no `bin/cc`, `bin/ohos-linker`, or `lib/ohos-sdk`:

| Source | `arm64` | `armv7a` | `x86_64` |
| --- | --- | --- | --- |
| Unaugmented upstream-source components | [Passed](test-results/arm64-stock-plain.json) | [Passed](test-results/armv7a-stock-plain.json) | [Passed](test-results/x86_64-stock-plain.json) |
| Official HTTPS direct install | [Passed](test-results/arm64-stock-official.json) | Target stdlib installed on ARM64 host and cross-compiled outputs verified signed | Target stdlib installed on ARM64 host and cross-compiled outputs verified signed |

## What was tested

- **Independent proxy & Cargo integration**: The external test SDK intentionally leaves linked outputs unsigned, while direct compiler calls and older Cargo caches serve as unsigned controls. Tests verify that rustup-managed proxies sign real linkers, response files, absolute `RUSTC`, Cargo config/env/CLI/workspace wrappers, Clippy, and final `cargo install` binaries; pre-policy unsigned caches are rebuilt. All three architectures collect temporary doctest ELFs to verify real self-signing, and cover isolated `HOME` directories without Cargo proxies. See [Auto-Signing Details](AUTO-SIGNING.md) for boundaries.
- **External test OpenSSL & `rustdoc` coverage**: Official ARM64 Cargo requires a newer OpenSSL than the pinned test image, so an external OpenSSL 3.6.3 library was built for testing. Because the official `minimal` distribution lacked `rustdoc`, doctest signing is covered across all three architectures via the unaugmented source-built components. Neither the test SDK nor test OpenSSL is packaged into `rustup` distributions; their builds and input hashes are archived in [test-fixtures.tar.gz](test-fixtures.tar.gz).
- **Native Rust & Cargo features**: Nine runtime/ABI checks per architecture, post-2038 file timestamps, threads, processes, networking, dynamic stdlib, coverage, Cargo build scripts, proc-macros, unit tests, doctests, Clippy, `rustfmt`, HTML docs, and `rust-analyzer` parsing. Cargo `crates.io` HTTPS queries passed certificate validation.
- **Self-signing enforcement**: Checks directly parse ELF `.codesign` sections and self-sign flags across `rustc` binaries, shared libraries, Cargo build scripts, proc-macros, test executables, and both debug and symbol-stripped release `cargo install` outputs. Generated and installed binaries are executed directly. Missing or failing signers leave no unsigned outputs, and failed forced installs preserve existing installed binaries. Rustup wraps the real selected SDK linker, and an existing `cc` in `PATH` also passes through the signing proxy.
- **Rustup lifecycle, self-update & TLS**: Covers real distribution installs, default/versioned/custom toolchains, directory overrides, all three OHOS std targets, component add/remove with signing-failure rollback, updates, and isolated self-uninstall. Official HTTPS update checks, signing-failure preservation, and real self-replacement (`1.29.2+ohos-fixture` manifest carrying the compiled `rustup 1.29.2` binary) ran across all three architectures. TLS tests confirm rejection of a non-CA leaf signed by an unknown root and acceptance after trusting the explicit root; Cargo likewise verifies both default system CAs and explicit CA configuration.
- **Full `rust-analyzer` & `file://` mirror (ARM64)**: Covers full `rust-analyzer` workspace analysis including stdlib source and proc-macros, as well as `file://` mirror installation of default `stable`, native compile/run, and self-uninstall. Distribution files, manifests, archive layout, and tool identities are verified by `mirror-verification.json` in `rust-patch`.

## Test environment and provenance

Tests ran on SHA-256-pinned full OpenHarmony QEMU systems using HVF on `arm64` and TCG on `armv7a` / `x86_64`. The latter two architectures used a private POSIX profile stopping graphical services (recorded in companion `rust-patch` under `docs/test-results/qemu-profiles/`), keeping kernel and system libraries identical to the pinned image. External network requests under the headless profile used a host CONNECT tunnel with TLS verified inside the guest binary. End-to-end orchestration steps are documented in companion `rust-patch` (`docs/TESTING.md`).

Source commits, patches, SDK metadata, final archives, native ELFs, signed samples, and logs are cross-linked by SHA-256 in [test-results/verification.json](test-results/verification.json) and [test-results/patch-application.json](test-results/patch-application.json). Upstream Rust source remains unmodified at its pinned commit, the Rustup patch passes clean-checkout replay checks, build logs are archived in [build-logs.tar.gz](build-logs.tar.gz), and structured device results reside in `docs/test-results/`. Initial deployment requires configuring the device signing tool per the [README](../README.md); subsequent default installs and native links self-sign automatically. Crates containing C/C++ code still require configuring matching OHOS C/C++ compilers, and custom linkers selected through the patched `rustup` are wrapped by the signing proxy. When using a standalone Rust package directly without `rustup`, replacing its default linker still requires preserving the signing step.
