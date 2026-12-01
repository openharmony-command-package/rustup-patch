#!/usr/bin/env python3
import argparse, json
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime, timezone
import manage, qemu

p = argparse.ArgumentParser()
p.add_argument("--arch", choices=list(manage.TARGETS), required=True)
a = p.parse_args()
r = manage.ROOT
t = manage.TARGETS[a.arch]
c = SimpleNamespace(arch=a.arch, work=(r.parent / "rust-patch/.work/qemu").resolve())
state = qemu.load(c)
qemu.hdc(c, "tconn", f"127.0.0.1:{c.port}", target=False)
g = "/data/local/tmp/rustup-patch"
version = f"{manage.VERSION}+ohos-fixture"
remote = g + f"/update-fixture/archive/{version}/{t}"
qemu.shell(c, f"mkdir -p {remote}")
qemu.hdc(c, "file", "send", r / f".work/build/{t}/release/rustup-init", remote + "/rustup-init")
script = f"""set -e
cd {g}
export HOME="$PWD/home" TMPDIR="$PWD/tmp" CARGO_HOME="$PWD/cargo-home" RUSTUP_HOME="$PWD/rustup-home"
export PATH="$CARGO_HOME/bin:/system/bin:/bin" RUSTUP_UPDATE_ROOT="file://$PWD/update-fixture"
printf "schema-version = '1'\\nversion = '{version}'\\n" > update-fixture/release-stable.toml
sha256sum update-fixture/archive/{version}/{t}/rustup-init
sha256sum "$CARGO_HOME/bin/rustup" > before.sha
stat -c %i "$CARGO_HOME/bin/rustup" > before.inode
export BINARY_SIGN_TOOL=/system/bin/false
if rustup self update > failed-sign.log 2>&1; then echo unexpected-signing-success; exit 1; fi
grep -q 'signing failed' failed-sign.log
sha256sum -c before.sha
stat -c %i "$CARGO_HOME/bin/rustup" > failed.inode
cmp before.inode failed.inode
echo SIGN_FAILURE_PRESERVED_CURRENT_INSTALL
export BINARY_SIGN_TOOL="$PWD/binary-sign-tool"
rustup self update
rustup --version
stat -c %i "$CARGO_HOME/bin/rustup" > after.inode
if cmp before.inode after.inode; then echo missing-self-replacement; exit 1; fi
for proxy in rustc cargo rustfmt cargo-clippy rust-analyzer; do test -x "$CARGO_HOME/bin/$proxy"; done
sha256sum "$CARGO_HOME/bin/rustup"
echo SELF_UPDATE_REPLACEMENT_OK
"""
output = qemu.shell(c, script, timeout=420)
log = r / "docs/test-results" / f"{a.arch}-self-update.log"
log.write_text(output)
assert "SIGN_FAILURE_PRESERVED_CURRENT_INSTALL" in output and "SELF_UPDATE_REPLACEMENT_OK" in output
report = dict(
    status="passed",
    arch=a.arch,
    scope="unsigned native self-update fixture, forced signer failure preserves installed binary/inode, successful download/sign/exec/self-replace preserves proxies",
    fixture_version=version,
    upstream=manage.LOCK["upstream"],
    patch_sha256=manage.digest(manage.PATCH),
    archive_sha256=manage.digest(r / "dist" / f"rustup-{manage.VERSION}-openharmony-{a.arch}.tar.gz"),
    unsigned_fixture_sha256=manage.digest(r / f".work/build/{t}/release/rustup-init"),
    log_sha256=manage.digest(log),
    tested_at=datetime.now(timezone.utc).isoformat(),
    qemu=state,
)
(r / "docs/test-results" / f"{a.arch}-self-update.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
print(a.arch + ": transactional self-update checks passed")
