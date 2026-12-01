#!/usr/bin/env python3
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parent.parent
LOCK = json.loads((ROOT / "manifest.json").read_text())
VERSION = LOCK["upstream"]["version"]
SOURCE = ROOT / ".work/upstream/rustup"
PATCH = ROOT / f"patches/rustup-ohos-{VERSION}.patch"
TARGETS = {x["name"]: x["triple"] for x in LOCK["targets"]}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def source_check():
    commit = subprocess.check_output(
        ["git", "-C", SOURCE, "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != LOCK["upstream"]["commit"]:
        raise SystemExit("upstream commit mismatch")
    diff = subprocess.check_output(["git", "-C", SOURCE, "diff", "--binary"])
    if diff != PATCH.read_bytes():
        raise SystemExit("source differs from the pinned patch")
    if subprocess.check_output(["git", "-C", SOURCE, "diff", "--cached", "--binary"]):
        raise SystemExit("upstream source has staged changes")
    if subprocess.check_output(
        ["git", "-C", SOURCE, "ls-files", "--others", "--exclude-standard"]
    ):
        raise SystemExit("upstream source has untracked files")


def sdk_root():
    sdk = Path(
        os.environ.get(
            "OHOS_NDK_HOME",
            "/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/native",
        )
    )
    if (sdk / "native").is_dir():
        sdk /= "native"
    if digest(sdk / "oh-uni-package.json") != LOCK["sdk"]["metadata_sha256"]:
        raise SystemExit("SDK metadata checksum mismatch")
    return sdk


def prepare():
    if not (SOURCE / ".git").exists():
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--branch",
                LOCK["upstream"]["tag"],
                LOCK["upstream"]["repository"],
                SOURCE,
            ],
            check=True,
        )
    if not subprocess.check_output(["git", "-C", SOURCE, "diff", "--binary"]):
        subprocess.run(["git", "-C", SOURCE, "apply", "--check", PATCH], check=True)
        subprocess.run(["git", "-C", SOURCE, "apply", PATCH], check=True)
    source_check()


def build(arch, jobs):
    source_check()
    patch_hash = digest(PATCH)
    triple = TARGETS[arch]
    sdk = sdk_root()
    cargo_bin = subprocess.check_output(
        ["rustup", "which", "--toolchain", "1.99.1", "cargo"], text=True
    ).strip()
    rustc_bin = subprocess.check_output(
        ["rustup", "which", "--toolchain", "1.99.1", "rustc"], text=True
    ).strip()
    environment = dict(os.environ)
    for key in (
        "CARGO",
        "RUSTC",
        "RUSTFLAGS",
        "CARGO_ENCODED_RUSTFLAGS",
        "RUSTC_WRAPPER",
        "RUSTC_WORKSPACE_WRAPPER",
        "RUSTUP_TOOLCHAIN",
        "RUSTUP_OVERRIDE_BUILD_TUPLE",
        "RUSTUP_OVERRIDE_BUILD_TRIPLE",
    ):
        environment.pop(key, None)
    underscored = triple.replace("-", "_")
    environment.update(
        {
            "CARGO": cargo_bin,
            "RUSTC": rustc_bin,
            "PATH": str(Path(cargo_bin).parent)
            + os.pathsep
            + environment.get("PATH", ""),
            "CARGO_TARGET_DIR": str(ROOT / ".work/build"),
            "CARGO_TARGET_"
            + underscored.upper()
            + "_LINKER": str(ROOT / f"scripts/cc-{arch}"),
            "CC_" + underscored: str(ROOT / f"scripts/cc-{arch}"),
            "AR_" + underscored: str(sdk / "llvm/bin/llvm-ar"),
            "CARGO_PROFILE_RELEASE_STRIP": "symbols",
        }
    )
    command = [
        cargo_bin,
        "build",
        "--locked",
        "--release",
        "--target",
        triple,
        "--no-default-features",
        "--features",
        "reqwest-rustls-tls",
        "-j",
        str(jobs),
    ]
    log = ROOT / f".work/build-{arch}.log"
    with log.open("w") as output:
        subprocess.run(
            command,
            cwd=SOURCE,
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            check=True,
        )
    source_check()
    if digest(PATCH) != patch_hash:
        raise SystemExit("patch changed during the build")
    binary = ROOT / f".work/build/{triple}/release/rustup-init"
    record = dict(
        arch=arch,
        triple=triple,
        upstream=LOCK["upstream"],
        patch_sha256=digest(PATCH),
        binary_sha256=digest(binary),
        command=command,
        sdk=LOCK["sdk"],
        compiler=subprocess.check_output([rustc_bin, "-Vv"], text=True),
        built_at=datetime.now(timezone.utc).isoformat(),
        build_log_sha256=digest(log),
    )
    (ROOT / f".work/build-{arch}.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f'{arch}: built {record["binary_sha256"]}', flush=True)


def package(arch):
    source_check()
    record = json.loads((ROOT / f".work/build-{arch}.json").read_text())
    binary = ROOT / f".work/build/{TARGETS[arch]}/release/rustup-init"
    if record["binary_sha256"] != digest(binary) or record["patch_sha256"] != digest(
        PATCH
    ):
        raise SystemExit("stale build")
    name = f'rustup-{LOCK["upstream"]["version"]}-openharmony-{arch}'
    prefix = ROOT / ".work/products" / name
    (prefix / "bin").mkdir(parents=True, exist_ok=True)
    shutil.copy2(binary, prefix / "bin/rustup-init")
    proxy = prefix / "bin/rustup"
    proxy.unlink(missing_ok=True)
    proxy.symlink_to("rustup-init")
    shutil.copy2(SOURCE / "rustup-init.sh", prefix / "rustup-init.sh")
    for filename in ("LICENSE-APACHE", "LICENSE-MIT"):
        shutil.copy2(SOURCE / filename, prefix / filename)
    for filename in ("install-ohos.sh",):
        shutil.copy2(ROOT / "runtime" / filename, prefix / filename)
    (prefix / "BUILD-INFO.json").write_text(json.dumps(record, indent=2) + "\n")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    archive = dist / (name + ".tar.gz")
    with tarfile.open(archive, "w:gz", compresslevel=6) as tf:
        tf.add(prefix, arcname=name)
    (dist / (archive.name + ".sha256")).write_text(
        digest(archive) + "  " + archive.name + "\n"
    )
    print(archive)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["prepare", "build", "package", "check"])
    p.add_argument("--arch", choices=[*TARGETS, "all"], default="all")
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    if a.command == "prepare":
        prepare()
    elif a.command == "check":
        source_check()
    else:
        for arch in TARGETS if a.arch == "all" else [a.arch]:
            if a.command == "build":
                build(arch, a.jobs)
            else:
                package(arch)


if __name__ == "__main__":
    main()
