#!/usr/bin/env python3
import argparse
import json
import tarfile
from datetime import datetime, timezone
from types import SimpleNamespace
import manage
import qemu

p = argparse.ArgumentParser()
p.add_argument("--arch", choices=list(manage.TARGETS), default="arm64")
a = p.parse_args()
r = manage.ROOT
mirror = r.parent / "rust-patch/dist/rust-dist-1.99.1"
fixture = r / ".work" / f"file-mirror-{a.arch}.tar"
triple = manage.TARGETS[a.arch]
files = ["configure-mirror.sh", "dist/channel-rust-stable.toml.in"]
files += [
    f"dist/2026-10-15/{part}-1.99.1-{triple}.tar.gz"
    for part in ["rustc", "rust-std", "cargo"]
]
with tarfile.open(fixture, "w") as tf:
    for name in files:
        tf.add(mirror / name, arcname="mirror/" + name)
c = SimpleNamespace(arch=a.arch, work=(r.parent / "rust-patch/.work/qemu").resolve())
state = qemu.load(c)
qemu.hdc(c, "tconn", f"127.0.0.1:{c.port}", target=False)
g = "/data/local/tmp/rustup-patch"
qemu.hdc(c, "file", "send", fixture, g + "/file-mirror.tar")
output = qemu.shell(
    c,
    f"""set -e
cd {g}
rm -rf file-mirror-test
mkdir -p file-mirror-test
cd file-mirror-test
tar -xf ../file-mirror.tar
sh mirror/configure-mirror.sh > mirror.env
cat mirror.env
. ./mirror.env
export HOME="$PWD/home" CARGO_HOME="$PWD/cargo-home" RUSTUP_HOME="$PWD/rustup-home" TMPDIR="$PWD/tmp"
export BINARY_SIGN_TOOL={g}/binary-sign-tool CARGO_TERM_COLOR=never
mkdir -p "$HOME" "$TMPDIR"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy SSL_CERT_FILE SSL_CERT_DIR
sh {g}/install/rustup-{manage.VERSION}-openharmony-{a.arch}/install-ohos.sh -y --no-modify-path --default-toolchain stable --profile minimal
export PATH="$CARGO_HOME/bin:/system/bin:/bin"
rustc -Vv
cargo -V
printf 'fn main() {{ println!("NATIVE_FILE_MIRROR_BINARY_OK"); }}\\n' > hello.rs
rustc hello.rs -o hello
./hello
rustup self uninstall -y
test ! -e "$RUSTUP_HOME"
echo OFFLINE_FILE_MIRROR_INSTALL_OK
""",
    timeout=1200,
)
assert (
    "NATIVE_FILE_MIRROR_BINARY_OK" in output
    and "OFFLINE_FILE_MIRROR_INSTALL_OK" in output
)
log = r / "docs/test-results" / f"{a.arch}-file-mirror.log"
log.write_text(output)
report = dict(
    status="passed",
    arch=a.arch,
    scope="native configure-mirror.sh, file:// minimal installer with default stable, no network proxy, native compile/run, isolated self-uninstall",
    archive_sha256=manage.digest(
        r / "dist" / f"rustup-{manage.VERSION}-openharmony-{a.arch}.tar.gz"
    ),
    patch_sha256=manage.digest(manage.PATCH),
    mirror_info_sha256=manage.digest(mirror / "MIRROR-INFO.json"),
    fixture_sha256=manage.digest(fixture),
    log_sha256=manage.digest(log),
    qemu=state,
    tested_at=datetime.now(timezone.utc).isoformat(),
)
(r / "docs/test-results" / f"{a.arch}-file-mirror.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
print(a.arch + ": offline file mirror install passed")
