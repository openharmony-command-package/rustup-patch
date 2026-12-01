# Third-Party Notices

This repository contains patches, build/packaging scripts, documentation, and validation evidence for running Rustup on OpenHarmony.

## Upstream and original license

- **rustup (`1.29.2`)**: Upstream repository <https://github.com/rust-lang/rustup.git>, pinned at tag `1.29.2` (commit `d8c92c6765f85625b20482e165066bf1e98e7297`) in [manifest.json](manifest.json). Dual-licensed under the MIT License and Apache License, Version 2.0; see [LICENSE-MIT](LICENSE-MIT) and [LICENSE-APACHE](LICENSE-APACHE).
- **Original repository additions**: The build, verification, and QEMU automation scripts, packaging wrappers, documentation, and patch maintenance tooling in this repository are maintained by `richerfu` and the `openharmony-command-package` contributors under the same MIT / Apache-2.0 dual license ([LICENSE-MIT](LICENSE-MIT) and [LICENSE-APACHE](LICENSE-APACHE)).

## External build and validation dependencies (not redistributed)

- **OpenHarmony Native SDK (`26.0.0.105` / API 26)**: External build dependency referenced via `OHOS_NDK_HOME` and pinned by `sdk.metadata_sha256` in [manifest.json](manifest.json). Retained under its own license and not redistributed in this repository or in `dist/` archives.
- **OpenHarmony QEMU test images (`ohos-qemu`)**: Full-system test images from <https://github.com/harmony-contrib/ohos-qemu.git> (revision `5cda62c3b9e5107cfbb303e42c30051bfb9c2571`), pinned by SHA-256 in [manifest.json](manifest.json). External test environment input only.
- **`binary-sign-tool` (`developtools_hapsigner`)**: OpenHarmony ELF code-signing tool (Apache-2.0). Required on-device at runtime via `BINARY_SIGN_TOOL` / `PATH` and used during native QEMU verification; not bundled in `dist/` archives.
- **Test-only OpenSSL 3.6.3 (`openssl-src` `300.6.1+3.6.3` + OpenSSL `util/mkdef.pl`)**: Built solely as an external test fixture via [scripts/build-test-openssl.py](scripts/build-test-openssl.py) for validating official ARM64 Cargo HTTPS runtime execution against the pinned QEMU system image (Apache-2.0); not shipped in Rustup archives.

Local validation results do not imply endorsement by any upstream or third-party project listed above.
