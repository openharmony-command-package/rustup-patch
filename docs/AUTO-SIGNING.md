# OHOS Automatic Self-Signing

English | [简体中文](AUTO-SIGNING.zh-CN.md)

This patch provides automatic ELF self-signing in `rustup` when running on an OpenHarmony host. Signing support is installed, updated, and uninstalled alongside `rustup` itself and applies to official or self-built toolchains invoked through `rustup`; invoking an absolute compiler path directly while bypassing `rustup` is outside this scope.

## Linker configuration

`rustup target add` installs target standard libraries only and does not provide SDK linkers or system libraries; see the [Rustup cross-compilation guide](https://rust-lang.github.io/rustup/cross-compilation.html). Provide a real OHOS linker/sysroot and a host-executable `binary-sign-tool` separately, for example:

```sh
export BINARY_SIGN_TOOL=/data/local/tmp/binary-sign-tool
export RUSTUP_OHOS_LINKER=/path/to/ohos-clang-wrapper
rustc hello.rs -o hello
cargo install --path ./my-app
```

Standard Cargo target configuration works as usual and is preserved by `rustup`:

```toml
[target.aarch64-unknown-linux-ohos]
linker = "/path/to/aarch64-unknown-linux-ohos-clang.sh"

[target.armv7-unknown-linux-ohos]
linker = "/path/to/armv7-unknown-linux-ohos-clang.sh"

[target.x86_64-unknown-linux-ohos]
linker = "/path/to/x86_64-unknown-linux-ohos-clang.sh"
```

For SDK Clang wrapper scripts and ARMv7 `softfp` flags, see the [official OHOS platform support documentation](https://doc.rust-lang.org/rustc/platform-support/openharmony.html). This patch does not force a C compiler to the front of the user's `PATH`. It wraps only the linker selected by the compiler: explicit selection first, then `RUSTUP_OHOS_LINKER`, then the target JSON linker, and finally `cc` in `PATH`.

## Proxy architecture and Cargo integration

Runtime proxies are created under `$RUSTUP_HOME/ohos-linker-v1/` and linked to the installed `rustup` binary. Linker proxies preserve the filename of the real linker binary so `rustc` retains its linker-flavor detection (`cc`/Clang vs `rust-lld`). Compiler and linker response files (`@file`) are parsed to identify the target, original linker, and output path, while forwarding original linker arguments to the real program. Non-OHOS targets do not receive a signing linker wrapper.

Cargo optimizes invocations by calling `rustc`/`rustdoc` directly instead of going through `rustup` shims. This patch sets dedicated rustup-managed `RUSTC_WRAPPER` and `RUSTDOC` entry points covering direct compiler paths, Clippy workspace builds, and doctests:

- Any existing `RUSTC_WRAPPER` is preserved as an inner wrapper; `RUSTC_WORKSPACE_WRAPPER` remains managed by Cargo.
- When `rustdoc` is not explicitly configured, the real `rustdoc` path is resolved from the selected toolchain, so `rustup run` also works with an isolated `CARGO_HOME` that lacks Cargo proxy shims.
- Wrapper and `rustdoc` settings in Cargo config files, environment variables, and `--config` arguments follow Cargo's normal precedence and relative-path resolution rules.

## Signing guarantees and build cache invalidation

After the real linker succeeds, the proxy invokes `binary-sign-tool ... -selfSign 1` on ELF `EXEC`/`DYN` outputs. At that point Cargo has not yet executed build scripts, loaded proc-macros, run tests, or copied `cargo install` binaries into the install prefix. If signing fails or the signer is missing, linking fails and the new output is deleted; a failing `cargo install --force` preserves any previously installed binary. Cargo preserves the signature when copying final binaries, and release symbol stripping occurs during linking.

`rustc -Vv` retains the original version, commit, and host fields while appending `rustup-ohos-signing: <policy-digest>`. Because Cargo includes the full verbose version output in build fingerprints, introducing or updating the signing policy triggers rebuilds of older unsigned caches instead of letting `cargo install --force` reuse stale unsigned binaries. Old cached artifacts may remain in `target/`, while the newly installed binary is freshly built and signed.

After `rustup self update` replaces `rustup`, the proxies continue pointing to the same installed binary path; `rustup self uninstall` removes the entire `RUSTUP_HOME`, including all proxies. Component ELFs installed or updated by `rustup` are signed independently by `rustup`'s component transaction logic.

## Verification boundaries

Independent signing checks were run using unaugmented upstream source component builds across all three architectures (`arm64`, `armv7a`, `x86_64`), as well as official Rust `1.99.1` binaries fetched directly over HTTPS on ARM64. Installed toolchains were verified to contain no `bin/cc`, `bin/ohos-linker`, or `lib/ohos-sdk`. An external test SDK that intentionally omits output signing, alongside direct compiler invocations and pre-policy Cargo caches, served as unsigned controls. Tests parse `.codesign` ELF sections and self-sign flags directly and execute the installed binaries. Full per-architecture evidence is recorded in `test-results/*-stock-*.json` (see [VALIDATION.md](VALIDATION.md)).

Because the pinned QEMU image ships OpenSSL `3.0.9`, while official ARM64 Cargo requires `SSL_get0_group_name`, the official-source check uses an external OpenSSL `3.6.3` runtime built via [scripts/build-test-openssl.py](../scripts/build-test-openssl.py). The official `minimal` profile tested did not ship an executable `rustdoc`; doctest signing was verified using the unaugmented upstream source component builds across all three architectures. The companion offline distribution includes `rustdoc` and runtime dependencies. Test SDK and OpenSSL fixtures are never packaged into `rustup` release artifacts.
