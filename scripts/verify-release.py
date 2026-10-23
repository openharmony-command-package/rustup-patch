#!/usr/bin/env python3
import argparse
import hashlib
import json
import subprocess
import tarfile
from pathlib import Path
import manage

p = argparse.ArgumentParser()
p.add_argument("--require-tests", action="store_true")
a = p.parse_args()
r = manage.ROOT
manage.source_check()
manage.sdk_root()
expected = {
    "arm64": (2, 183, "/lib/ld-musl-aarch64.so.1"),
    "armv7a": (1, 40, "/lib/ld-musl-arm.so.1"),
    "x86_64": (2, 62, "/lib/ld-musl-x86_64.so.1"),
}
results = []
for arch, triple in manage.TARGETS.items():
    name = f"rustup-1.29.2-openharmony-{arch}"
    prefix = r / ".work/products" / name
    archive = r / "dist" / (name + ".tar.gz")
    record = json.loads((prefix / "BUILD-INFO.json").read_text())
    binary = prefix / "bin/rustup-init"
    assert record["upstream"] == manage.LOCK["upstream"]
    assert record["patch_sha256"] == manage.digest(manage.PATCH)
    assert record["binary_sha256"] == manage.digest(binary)
    assert (r / "dist" / (archive.name + ".sha256")).read_text().split()[
        0
    ] == manage.digest(archive)
    with tarfile.open(archive) as tf:
        for member in tf.getmembers():
            if member.isfile():
                local = prefix / Path(member.name).relative_to(name)
                assert hashlib.sha256(
                    tf.extractfile(member).read()
                ).hexdigest() == manage.digest(local), member.name
    header = binary.read_bytes()[:64]
    cls, machine, loader = expected[arch]
    assert header[:4] == b"\x7fELF" and header[4] == cls and header[5] == 1
    assert int.from_bytes(header[18:20], "little") == machine
    if arch == "armv7a":
        assert not int.from_bytes(header[36:40], "little") & 0x400
    elf = subprocess.check_output(
        [
            "/opt/homebrew/opt/llvm/bin/llvm-readelf",
            "-l",
            "-d",
            "--version-info",
            binary,
        ],
        text=True,
    )
    assert loader in elf
    assert "Name: GLIBC_" not in elf
    assert "libssl.so" not in elf and "libcrypto.so" not in elf
    if a.require_tests:
        for suite in ("basic", "self-update", "tls", "toolchain"):
            report = json.loads(
                (r / "docs/test-results" / f"{arch}-{suite}.json").read_text()
            )
            assert report["status"] == "passed"
            assert report["archive_sha256"] == manage.digest(archive)
            assert report["patch_sha256"] == manage.digest(manage.PATCH)
            assert report["log_sha256"] == manage.digest(
                r / "docs/test-results" / f"{arch}-{suite}.log"
            )
            if suite == "self-update":
                assert report["unsigned_fixture_sha256"] == manage.digest(binary)
            if suite == "tls":
                assert report["certificate_sha256"] == manage.digest(
                    r / "docs/test-results/tls-root.pem"
                )
                assert report["leaf_certificate_sha256"] == manage.digest(
                    r / "docs/test-results/tls-leaf.pem"
                )
            if suite == "toolchain":
                assert report["mirror_info_sha256"] == manage.digest(
                    r.parent / "rust-patch/dist/rust-dist-1.99.1/MIRROR-INFO.json"
                )
    results.append(
        dict(
            arch=arch,
            status="passed",
            binary_sha256=manage.digest(binary),
            archive_sha256=manage.digest(archive),
        )
    )
report = dict(
    status="passed",
    upstream=manage.LOCK["upstream"],
    patch_sha256=manage.digest(manage.PATCH),
    targets=results,
    native_tests_required=a.require_tests,
)
(r / "docs/test-results/verification.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
print(json.dumps(report, indent=2))
