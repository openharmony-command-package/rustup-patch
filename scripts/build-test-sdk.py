#!/usr/bin/env python3
"""Build an external, unsigned-output SDK linker fixture for native signing tests."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
from pathlib import Path
import manage

p = argparse.ArgumentParser()
p.add_argument("--arch", choices=[*manage.TARGETS, "all"], default="all")
a = p.parse_args()
r = manage.ROOT
rust = r.parent / "rust-patch"
for arch in manage.TARGETS if a.arch == "all" else [a.arch]:
    triple = manage.TARGETS[arch]
    sdk = manage.sdk_root()
    base = r / ".work/test-sdk" / arch
    if base.exists():
        shutil.rmtree(base)
    (base / "bin").mkdir(parents=True, exist_ok=True)
    source = (rust / "runtime/ohos-linker.rs").read_text()
    start = source.index("    let signer =")
    end = source.index("    Ok(0)", start)
    source = source[:start] + source[end:]
    source = source.replace("use std::fs;\n", "")
    source = source.replace('    let mut output = PathBuf::from("a.out");\n', "")
    source = source.replace("            output = PathBuf::from(dest);\n", "")
    source = source.replace("use std::path::PathBuf;\n", "")
    source = source.replace(
        "    let triple = match env::consts::ARCH {",
        """    let command = env::args().next().unwrap_or_default();
    let target_arch = if command.contains("x86_64-") { "x86_64" }
        else if command.contains("armv7-") { "arm" }
        else if command.contains("aarch64-") { "aarch64" }
        else { env::consts::ARCH };
    let triple = match target_arch {""",
    )
    source = source.replace(
        "    let machine = match env::consts::ARCH {",
        "    let machine = match target_arch {",
    )
    source = source.replace(
        '    let sdk = prefix.join("lib/ohos-sdk");',
        '    let sdk = prefix.join("lib/ohos-sdk").join(triple);',
    )
    source = source.replace(
        'rustlib.join("bin/rust-lld")', 'prefix.join("libexec/rust-lld")'
    )
    source_file = base / "unsigned-cc.rs"
    source_file.write_text(source)
    subprocess.run(
        [
            "rustc",
            "+1.99.1",
            "--edition=2024",
            "--target",
            triple,
            "-C",
            f"linker={r}/scripts/cc-{arch}",
            "-C",
            "opt-level=2",
            "-C",
            "strip=symbols",
            source_file,
            "-o",
            base / "bin/cc",
        ],
        check=True,
    )
    for target in manage.TARGETS.values():
        name = target.split("-")[0] + "-cc"
        link = base / "bin" / name
        link.unlink(missing_ok=True)
        link.symlink_to("cc")
    for target_arch, target in manage.TARGETS.items():
        source_resources = (
            rust
            / ".work/products"
            / f"rust-1.99.1-openharmony-{target_arch}"
            / "lib/ohos-sdk"
        )
        shutil.copytree(
            source_resources, base / "lib/ohos-sdk" / target, dirs_exist_ok=True
        )
    product = rust / ".work/products" / f"rust-1.99.1-openharmony-{arch}"
    for relative in ["lib/libc++_shared.so", f"lib/rustlib/{triple}/bin/rust-lld"]:
        dest = base / (
            "libexec/rust-lld" if relative.endswith("/rust-lld") else relative
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(product / relative, dest)
    for path in (product / "lib").glob("libLLVM*"):
        if path.is_file():
            with path.open("rb") as stream:
                if stream.read(4) == b"\x7fELF":
                    shutil.copy2(path, base / "lib" / path.name)
    if arch == "arm64":
        openssl = r / ".work/independent-sdk/openssl-arm64"
        for name in ["libssl.so.3", "libcrypto.so.3"]:
            shutil.copy2(openssl / name, base / "lib" / name)
        for name in ["libssl", "libcrypto"]:
            dest = base / "lib" / (name + ".so")
            dest.unlink(missing_ok=True)
            dest.symlink_to(name + ".so.3")
        zlib = base / "lib/libz.so"
        zlib.unlink(missing_ok=True)
        zlib.symlink_to("/system/lib64/platformsdk/libz.so")
    record = {
        str(path.relative_to(base)): manage.digest(path)
        for path in base.rglob("*")
        if path.is_file() and not path.is_symlink()
    }
    (base / "SDK-FIXTURE.json").write_text(
        json.dumps(
            dict(
                arch=arch,
                sdk=manage.LOCK["sdk"],
                purpose="external linker fixture: links real OHOS ELF, intentionally does not sign generated outputs",
                files=record,
            ),
            indent=2,
        )
        + "\n"
    )
    archive = r / ".work/test-sdk" / f"sdk-{arch}.tar.gz"
    with tarfile.open(archive, "w:gz", compresslevel=1) as tf:
        for name in ["bin", "lib", "libexec", "SDK-FIXTURE.json"]:
            tf.add(base / name, arcname="sdk/" + name)
    print(archive, flush=True)
