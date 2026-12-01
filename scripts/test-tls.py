#!/usr/bin/env python3
import argparse, json, shutil
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime, timezone
import manage, qemu

p = argparse.ArgumentParser()
p.add_argument("--arch", choices=list(manage.TARGETS), required=True)
a = p.parse_args()
r = manage.ROOT
c = SimpleNamespace(arch=a.arch, work=(r.parent / "rust-patch/.work/qemu").resolve())
state = qemu.load(c)
qemu.hdc(c, "tconn", f"127.0.0.1:{c.port}", target=False)
cert = r.parent / "rust-patch/.work/tls-fixture/cert.pem"
leaf = cert.parent / "leaf.pem"
shutil.copy2(cert, r / "docs/test-results/tls-root.pem")
shutil.copy2(leaf, r / "docs/test-results/tls-leaf.pem")
g = "/data/local/tmp/rustup-patch"
qemu.hdc(c, "file", "send", cert, g + "/test-root.pem")
script = f"""set -e
cd {g}
export HOME="$PWD/home" TMPDIR="$PWD/tmp" CARGO_HOME="$PWD/cargo-home" RUSTUP_HOME="$PWD/rustup-home"
export PATH="$CARGO_HOME/bin:/system/bin:/bin" RUSTUP_UPDATE_ROOT=https://10.0.2.2:18894
unset SSL_CERT_FILE SSL_CERT_DIR HTTPS_PROXY https_proxy
if rustup self update > untrusted.log 2>&1; then echo unexpected-untrusted-TLS-success; exit 1; fi
cat untrusted.log
grep -Ei 'UnknownIssuer|unknown issuer|unknown ca|certificate' untrusted.log
echo UNTRUSTED_TLS_REJECTED
export SSL_CERT_FILE="$PWD/test-root.pem"
rustup self update
echo EXPLICIT_CA_TLS_ACCEPTED
"""
output = qemu.shell(c, script, timeout=420)
log = r / "docs/test-results" / f"{a.arch}-tls.log"
log.write_text(output)
assert "UNTRUSTED_TLS_REJECTED" in output and "EXPLICIT_CA_TLS_ACCEPTED" in output
report = dict(
    status="passed",
    arch=a.arch,
    scope="reject untrusted IP-SAN TLS endpoint; accept same endpoint only after explicit SSL_CERT_FILE trust",
    certificate_sha256=manage.digest(cert),
    leaf_certificate_sha256=manage.digest(leaf),
    archive_sha256=manage.digest(
        r / "dist" / f"rustup-{manage.VERSION}-openharmony-{a.arch}.tar.gz"
    ),
    patch_sha256=manage.digest(manage.PATCH),
    log_sha256=manage.digest(log),
    tested_at=datetime.now(timezone.utc).isoformat(),
    qemu=state,
)
(r / "docs/test-results" / f"{a.arch}-tls.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
print(a.arch + ": TLS verification checks passed")
