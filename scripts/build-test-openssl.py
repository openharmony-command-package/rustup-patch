#!/usr/bin/env python3
"""Build the shared OpenSSL runtime required by the official ARM64 Cargo fixture."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import urllib.request
import manage

p = argparse.ArgumentParser()
p.add_argument("--jobs", type=int, default=6)
a = p.parse_args()
r = manage.ROOT
work = r / ".work/independent-sdk"
work.mkdir(parents=True, exist_ok=True)
version = "300.6.1+3.6.3"
archive_hash = "46eb8fb9fb3b61ce1c0f8a026c4c1a0714d3a9e138e7fbde78753ce2babc3846"
mkdef_hash = "0e57578fbdf54b6093cd40fee8da2728710d2518fb329e8f1acfda1d98486eaa"
archive = work / f"openssl-src-{version}.crate"
if not archive.exists():
    cached = next(
        (Path.home() / ".cargo/registry/cache").glob(f"*/{archive.name}"), None
    )
    if cached:
        shutil.copy2(cached, archive)
    else:
        urllib.request.urlretrieve(
            f"https://static.crates.io/crates/openssl-src/{archive.name}", archive
        )
assert manage.digest(archive) == archive_hash
extracted = work / f"openssl-src-{version}"
with tarfile.open(archive) as tf:
    tf.extractall(work, filter="data")
build = work / "openssl-arm64"
if build.exists():
    shutil.rmtree(build)
shutil.move(extracted / "openssl", build)
shutil.rmtree(extracted)
mkdef_url = (
    "https://raw.githubusercontent.com/openssl/openssl/openssl-3.6.3/util/mkdef.pl"
)
urllib.request.urlretrieve(mkdef_url, build / "util/mkdef.pl")
assert manage.digest(build / "util/mkdef.pl") == mkdef_hash
environment = dict(os.environ)
environment.update(
    CC=str(r / "scripts/cc-arm64"),
    AR=str(manage.sdk_root() / "llvm/bin/llvm-ar"),
    RANLIB=str(manage.sdk_root() / "llvm/bin/llvm-ranlib"),
    LC_ALL="C",
    LC_CTYPE="C",
    LANG="C",
)
commands = [
    [
        "perl",
        "Configure",
        "linux-aarch64",
        "shared",
        "no-tests",
        "no-module",
        "--prefix=/data/local/tmp/openssl3",
    ],
    ["make", f"-j{a.jobs}", "build_libs"],
]
log = work / "openssl-arm64.log"
with log.open("w") as output:
    for command in commands:
        subprocess.run(
            command,
            cwd=build,
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            check=True,
        )
record = dict(
    purpose="test-only external OpenSSL runtime for official ARM64 Cargo; not shipped in Rustup products",
    crate_version=version,
    crate_sha256=archive_hash,
    missing_upstream_file=dict(url=mkdef_url, sha256=mkdef_hash),
    commands=commands,
    sdk=manage.LOCK["sdk"],
    log_sha256=manage.digest(log),
    files={
        name: manage.digest(build / name) for name in ["libssl.so.3", "libcrypto.so.3"]
    },
)
(work / "openssl-arm64.json").write_text(json.dumps(record, indent=2) + "\n")
print(build)
