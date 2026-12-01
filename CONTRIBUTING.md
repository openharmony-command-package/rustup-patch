# Contributing

English | [简体中文](CONTRIBUTING.zh-CN.md)

Runtime usage is documented in [README.md](README.md). Source preparation, builds, patch maintenance, and QEMU test workflows are documented in [docs/BUILD.md](docs/BUILD.md).

## Repository layout

| Path | Contents |
|---|---|
| `manifest.json` | Pinned upstream rustup commit, OpenHarmony SDK, target triples, and QEMU image checksums |
| `patches/` | Reusable `rustup-ohos-1.29.2.patch` and its SHA-256 checksum file |
| `runtime/` | On-device installation wrapper (`install-ohos.sh`) bundled into release archives |
| `scripts/` | Build, packaging, C/C++ wrapper, patch verification, and QEMU validation scripts |
| `docs/` | Bilingual guides, tool versions, release snapshots, build logs, test fixtures, and device test results |
| `.work/`, `dist/`, `artifacts/` | Local generated files and archives; ignored by Git |

## Modifying the patch

1. Run `python3 scripts/manage.py prepare` to clone the pinned upstream commit and apply `patches/rustup-ohos-1.29.2.patch`.
2. Edit files in `.work/upstream/rustup/`.
3. Export the updated binary diff and checksum:
   ```sh
   git -C .work/upstream/rustup diff --binary > patches/rustup-ohos-1.29.2.patch
   (cd patches && shasum -a 256 rustup-ohos-1.29.2.patch > rustup-ohos-1.29.2.patch.sha256)
   ```
   Update [manifest.json](manifest.json) if the upstream version, SDK, or QEMU pins change.
4. Verify clean-checkout patch replay with `python3 scripts/check-patch.py`.
5. Rebuild, repackage, and rerun validation so the reports in `docs/test-results/` match the new `patch_sha256` and archive checksums.

## Preserving validation provenance

- Do **not** modify `patches/rustup-ohos-1.29.2.patch`, `runtime/install-ohos.sh`, `manifest.json`, `scripts/test-stock-toolchain.py`, or any committed file under `docs/test-results/`, `docs/build-logs.*`, or `docs/test-fixtures.*` unless you are refreshing the full build and validation suite together.
- `scripts/verify-release.py --require-tests` strictly enforces SHA-256 consistency across the patch, compiled binaries, packaged archives, test fixtures, test scripts, and test reports.
- Keep `.work/`, `dist/`, and `artifacts/` out of Git. Binary archives are published as separate release assets rather than committed to the repository.
- Keep English and Simplified Chinese documentation (`README*.md`, `CONTRIBUTING*.md`, `docs/BUILD*.md`, `docs/AUTO-SIGNING*.md`, `docs/VALIDATION*.md`) synchronized.
