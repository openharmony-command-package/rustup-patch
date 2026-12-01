#!/usr/bin/env python3
import argparse, json, tarfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import manage, qemu

p = argparse.ArgumentParser()
p.add_argument("--arch", choices=list(manage.TARGETS), required=True)
p.add_argument("--dist-server", default="http://10.0.2.2:18891")
p.add_argument("--analyze", action="store_true")
a = p.parse_args()
r = manage.ROOT
triple = manage.TARGETS[a.arch]
c = SimpleNamespace(arch=a.arch, work=(r.parent / "rust-patch/.work/qemu").resolve())
state = qemu.load(c)
qemu.hdc(c, "tconn", f"127.0.0.1:{c.port}", target=False)
g = "/data/local/tmp/rustup-patch"
fixture = r / ".work" / f"interoperability-{a.arch}.tar.gz"
with tarfile.open(fixture, "w:gz") as tf:
    tf.add(r.parent / "rust-patch/tests/fixture", arcname="fixture")
qemu.hdc(c, "file", "send", fixture, g + "/interoperability.tar.gz")
other = [t for t in manage.TARGETS.values() if t != triple]
analysis = (
    'rust-analyzer analysis-stats "$PWD"\necho NATIVE_ANALYZER_PROJECT_OK\n'
    if a.analyze
    else "rust-analyzer parse < src/main.rs > syntax.tree\ntest -s syntax.tree\n"
)
script = f"""set -e
cd {g}
rm -rf interoperability
mkdir -p interoperability/home interoperability/tmp
cd interoperability
export HOME="$PWD/home" CARGO_HOME="$PWD/cargo-home" RUSTUP_HOME="$PWD/rustup-home" TMPDIR="$PWD/tmp"
export BINARY_SIGN_TOOL={g}/binary-sign-tool RUSTUP_DIST_SERVER={a.dist_server} RUSTUP_UPDATE_ROOT={a.dist_server}/rustup
export CARGO_TERM_COLOR=never CARGO_BUILD_JOBS=2
sh {g}/install/rustup-{manage.VERSION}-openharmony-{a.arch}/install-ohos.sh -y --no-modify-path --default-toolchain none --profile minimal
export PATH="$CARGO_HOME/bin:/system/bin:/bin"
rustup toolchain install stable --profile minimal --no-self-update
rustup default stable
rustup show
rustc -Vv
cargo -V
unset SSL_CERT_FILE SSL_CERT_DIR
export HTTPS_PROXY=http://10.0.2.2:18892 CARGO_HTTP_TIMEOUT=90
export SSL_CERT_FILE={g}/test-root.pem
if cargo search serde --registry crates-io --limit 1 > explicit-ca.log 2>&1; then echo unexpected-public-registry-trust; exit 1; fi
grep -Ei 'certificate|issuer' explicit-ca.log
echo CARGO_EXPLICIT_CA_RESPECTED
unset SSL_CERT_FILE
cargo search serde --registry crates-io --limit 1
echo CARGO_PLATFORM_CA_DEFAULT_OK
unset HTTPS_PROXY
rustup which rustc
sha256sum "$RUSTUP_HOME/toolchains/stable-{triple}/bin/rustc" > before-rustc.sha
export BINARY_SIGN_TOOL=/system/bin/false
if rustup component add rustfmt > signing-failure.log 2>&1; then echo unexpected-component-signing-success; exit 1; fi
grep -q 'signing failed' signing-failure.log
sha256sum -c before-rustc.sha
if rustup component list --installed | grep '^rustfmt'; then echo partial-component-remained; exit 1; fi
rustc -V
echo COMPONENT_SIGN_FAILURE_ROLLED_BACK
export BINARY_SIGN_TOOL={g}/binary-sign-tool
rustup component add rustfmt clippy rust-analyzer rust-src
rustup target add {' '.join(other)}
rustup component list --installed
rustup target list --installed
rustup toolchain install 1.99.1 --profile minimal --no-self-update
rustup run 1.99.1 rustc -V
rustup toolchain link linked "$RUSTUP_HOME/toolchains/stable-{triple}"
rustup run linked rustc -V
cd ..
tar -xzf interoperability.tar.gz -C interoperability
cd interoperability/fixture
rustup override set stable
rustup show active-toolchain
cargo test --offline -- --test-threads=1
cargo run --offline
cargo clippy --offline -- -D warnings
cargo fmt -- --check
cargo doc --offline --no-deps
{analysis}
rustup override unset
cd ..
rustup toolchain uninstall linked 1.99.1
rustup component remove rustfmt
rustup component add rustfmt
rustfmt --version
rustup update stable --no-self-update
rustup show
rustup self uninstall -y
test ! -e "$CARGO_HOME/bin/rustup"
test ! -e "$RUSTUP_HOME"
echo ISOLATED_SELF_UNINSTALL_OK
echo RUSTUP_REAL_TOOLCHAIN_INTEROPERABILITY_OK
"""
output = qemu.shell(c, script, timeout=2400)
log = r / "docs/test-results" / f"{a.arch}-toolchain.log"
log.write_text(output)
assert (
    "COMPONENT_SIGN_FAILURE_ROLLED_BACK" in output
    and "RUSTUP_REAL_TOOLCHAIN_INTEROPERABILITY_OK" in output
)
for target in manage.TARGETS.values():
    assert target in output
report = dict(
    status="passed",
    arch=a.arch,
    scope="real native Rust dist install, default/proxies, transactional component signing failure, component add/remove, all OHOS std targets, versioned/custom toolchains, override, native Cargo/proc-macro/build-script/rustdoc/fmt/Clippy/analyzer, update, isolated self-uninstall",
    archive_sha256=manage.digest(
        r / "dist" / f"rustup-{manage.VERSION}-openharmony-{a.arch}.tar.gz"
    ),
    patch_sha256=manage.digest(manage.PATCH),
    mirror_info_sha256=manage.digest(
        r.parent / "rust-patch/dist/rust-dist-1.99.1/MIRROR-INFO.json"
    ),
    analyzer_project=a.analyze,
    qemu=state,
    log_sha256=manage.digest(log),
    tested_at=datetime.now(timezone.utc).isoformat(),
)
(r / "docs/test-results" / f"{a.arch}-toolchain.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
print(a.arch + ": real Rustup/Rust toolchain integration passed")
