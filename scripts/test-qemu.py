#!/usr/bin/env python3
import argparse, hashlib, json, re, shlex
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import qemu
import manage

p = argparse.ArgumentParser()
p.add_argument("--arch", choices=list(manage.TARGETS), required=True)
p.add_argument("--signer", type=Path, required=True)
p.add_argument("--https-proxy")
a = p.parse_args()
r = manage.ROOT
c = SimpleNamespace(arch=a.arch, work=(r.parent / "rust-patch/.work/qemu").resolve())
state = qemu.load(c)
qemu.hdc(c, "tconn", f"127.0.0.1:{c.port}", target=False)
name = f"rustup-{manage.VERSION}-openharmony-{a.arch}"
archive = r / "dist" / (name + ".tar.gz")
guest = "/data/local/tmp/rustup-patch"
qemu.shell(c, f"mkdir -p {guest}/install {guest}/home {guest}/tmp")
qemu.hdc(c, "file", "send", archive, guest + "/runtime.tar.gz")
qemu.hdc(c, "file", "send", a.signer.resolve(), guest + "/binary-sign-tool")
proxy = f"export HTTPS_PROXY={shlex.quote(a.https_proxy)}\n" if a.https_proxy else ""
script = f"""set -e
{proxy}
cd {guest}
chmod 755 binary-sign-tool
export BINARY_SIGN_TOOL="$PWD/binary-sign-tool" HOME="$PWD/home" TMPDIR="$PWD/tmp"
export CARGO_HOME="$PWD/cargo-home" RUSTUP_HOME="$PWD/rustup-home"
tar -xzf runtime.tar.gz -C install
sh install/{name}/install-ohos.sh -y --no-modify-path --default-toolchain none --profile minimal
export PATH="$CARGO_HOME/bin:/system/bin:/bin"
rustup --version
rustup show
rustup show home
rustup set profile minimal
rustup set auto-self-update disable
rustup completions bash > completion.bash
test -s completion.bash
for proxy in rustc rustdoc cargo rustfmt cargo-fmt cargo-clippy clippy-driver rust-analyzer; do test -x "$CARGO_HOME/bin/$proxy"; done
if rustup run absent rustc --version > missing.log 2>&1; then echo unexpected-missing-toolchain-success; exit 1; fi
grep -q absent missing.log
rustup self update
echo RUSTUP_BASIC_OK
sha256sum "$CARGO_HOME/bin/rustup"
"""
output = qemu.shell(c, script, timeout=420)
log = r / "docs/test-results" / f"{a.arch}-basic.log"
log.parent.mkdir(parents=True, exist_ok=True)
log.write_text(output)
assert "Default host: " + manage.TARGETS[a.arch] in output, output
assert "RUSTUP_BASIC_OK" in output
report = dict(
    status="passed",
    scope="native rustup install, host detection, proxies, settings, completions, missing-toolchain error, official HTTPS self-update check",
    arch=a.arch,
    triple=manage.TARGETS[a.arch],
    archive_sha256=manage.digest(archive),
    binary_sha256=manage.digest(r / f".work/build/{manage.TARGETS[a.arch]}/release/rustup-init"),
    patch_sha256=manage.digest(manage.PATCH),
    signer_sha256=manage.digest(a.signer),
    qemu=state,
    log_sha256=manage.digest(log),
    tested_at=datetime.now(timezone.utc).isoformat(),
)
report["https_proxy"] = a.https_proxy
(r / "docs/test-results" / f"{a.arch}-basic.json").write_text(json.dumps(report, indent=2) + "\n")
print(a.arch + ": native rustup basic checks passed")
