#!/usr/bin/env python3
import argparse, hashlib, json, shlex, struct, tarfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import manage, qemu


def codesign(data):
    if data[4] == 2:
        off = struct.unpack_from("<Q", data, 40)[0]
        size, count, strings = struct.unpack_from("<HHH", data, 58)
        section = lambda n: struct.unpack_from("<IIQQQQIIQQ", data, off + n * size)
    else:
        off = struct.unpack_from("<I", data, 32)[0]
        size, count, strings = struct.unpack_from("<HHH", data, 46)
        section = lambda n: struct.unpack_from("<IIIIIIIIII", data, off + n * size)
    names = section(strings)
    names = data[names[4] : names[4] + names[5]]
    for n in range(count):
        entry = section(n)
        if names[entry[0] :].split(b"\0", 1)[0] == b".codesign":
            sig = data[entry[4] : entry[4] + entry[5]]
            assert entry[4] % 4096 == 0 and len(sig) >= 4096 and len(sig) % 4096 == 0
            assert struct.unpack_from("<I", sig, 120)[0] & 0x10
            return sig
    return None


p = argparse.ArgumentParser()
p.add_argument("--arch", choices=list(manage.TARGETS), required=True)
p.add_argument("--source", choices=["official", "plain"], default="plain")
p.add_argument("--reuse-sdk", action="store_true")
a = p.parse_args()
assert a.source != "official" or a.arch == "arm64"
r = manage.ROOT
rust = r.parent / "rust-patch"
triple = manage.TARGETS[a.arch]
case = a.arch + "-stock-" + a.source
work = r / ".work" / case
work.mkdir(exist_ok=True)
fixture = work / "fixture.tar.gz"
with tarfile.open(fixture, "w:gz") as tf:
    tf.add(rust / "tests/fixture", arcname="project")
c = SimpleNamespace(arch=a.arch, work=(rust / ".work/qemu").resolve())
state = qemu.load(c)
qemu.hdc(c, "tconn", f"127.0.0.1:{c.port}", target=False)
g = "/data/local/tmp/rustup-stock/" + case
sdk_parent = "/data/local/tmp/rustup-test-sdk-" + a.arch
sdk = sdk_parent + "/sdk"
qemu.shell(c, f"mkdir -p {g} {sdk_parent}")
archive = r / "dist" / f"rustup-{manage.VERSION}-openharmony-{a.arch}.tar.gz"
qemu.hdc(c, "file", "send", archive, g + "/rustup.tar.gz")
qemu.hdc(c, "file", "send", fixture, g + "/fixture.tar.gz")
sdk_archive = r / ".work/test-sdk" / f"sdk-{a.arch}.tar.gz"
input_files = {
    "archive_sha256": archive,
    "patch_sha256": manage.PATCH,
    "sdk_fixture_sha256": sdk_archive,
    "test_script_sha256": Path(__file__),
    "project_fixture_sha256": fixture,
}
if a.source == "plain":
    input_files["plain_components_sha256"] = (
        r / ".work/plain-mirror/PLAIN-COMPONENTS.json"
    )
input_hashes = {key: manage.digest(path) for key, path in input_files.items()}
if not a.reuse_sdk:
    qemu.hdc(c, "file", "send", sdk_archive, sdk_parent + "/sdk.tar.gz")
    qemu.shell(
        c,
        f"""set -e
cd {sdk_parent}
rm -rf sdk
tar -xzf sdk.tar.gz
for file in sdk/bin/cc sdk/libexec/rust-lld sdk/lib/libLLVM* sdk/lib/libc++_shared.so sdk/lib/libssl.so.3 sdk/lib/libcrypto.so.3; do
 if test -f "$file" && [ "$(head -c 4 "$file")" = "$(printf '\\177ELF')" ]; then /data/local/tmp/rustup-patch/binary-sign-tool sign -inFile "$file" -outFile "$file" -selfSign 1; fi
done
""",
        timeout=600,
    )
dist = (
    "https://static.rust-lang.org"
    if a.source == "official"
    else "http://10.0.2.2:18895"
)
wrapper = lambda name: shlex.quote(
    f'#!/system/bin/sh\nprintf "{name}\\n" >> "$STOCK_WRAPPER_LOG"\nexec "$@"\n'
)
collector = shlex.quote("""#!/system/bin/sh
input=
while test "$#" -gt 0; do
 if test "$1" = -inFile; then input="$2"; break; fi
 shift
done
test -n "$input"
/data/local/tmp/rustup-patch/binary-sign-tool sign -inFile "$input" -outFile "$input" -selfSign 1 || exit $?
printf '%s\\n' "$input" >> "$STOCK_SIGNER_LOG"
hash=$(sha256sum "$input")
hash=${hash%% *}
cp "$input" "$STOCK_SIGNED_OUTPUT_DIR/$hash.elf"
""")
doc_wrapper = shlex.quote("""#!/system/bin/sh
printf 'RUSTDOC_CONFIG_WRAPPER_CALLED\\n' >> "$STOCK_RUSTDOC_LOG"
exec "$STOCK_REAL_RUSTDOC" "$@"
""")
cross = ""
if a.arch == "arm64" and a.source == "official":
    cross = f"""
rustup target add armv7-unknown-linux-ohos x86_64-unknown-linux-ohos
printf '%s\\n' '#![no_std]' '#![no_main]' '#[link(name="c")] unsafe extern "C" {{ fn _Exit(code: i32) -> !; }}' '#[unsafe(no_mangle)] pub extern "C" fn _start() -> ! {{ unsafe {{ _Exit(0) }} }}' '#[panic_handler] fn panic(_: &core::panic::PanicInfo) -> ! {{ loop {{}} }}' > "$root/bare.rs"
for target in armv7-unknown-linux-ohos x86_64-unknown-linux-ohos; do
 case "$target" in arm*) loader=arm;; *) loader=x86_64;; esac
 printf '%s\\n' "$root/bare.rs" --target "$target" -C panic=abort -C "linker=$tc/lib/rustlib/{triple}/bin/rust-lld" -C "link-arg=-L{sdk}/lib/ohos-sdk/$target" -C "link-arg=--dynamic-linker=/lib/ld-musl-$loader.so.1" -o "$root/evidence/cross-$target" > "$root/compiler.args"
 rustc @"$root/compiler.args"
done
echo RUSTUP_TARGET_ADD_CROSS_SIGNATURES_OK
"""
script = f"""set -e
cd {g}
rm -rf home cargo-home no-proxies-cargo rustup-home tmp project target target-env target-cli target-clippy cache cache-target cache-installed installed-debug installed-release evidence
root="$PWD"
mkdir -p home tmp evidence cache/src
tar -xzf rustup.tar.gz
tar -xzf fixture.tar.gz
export HOME="$root/home" CARGO_HOME="$root/cargo-home" RUSTUP_HOME="$root/rustup-home" TMPDIR="$root/tmp"
export PATH="{sdk}/bin:/system/bin:/bin" LD_LIBRARY_PATH="{sdk}/lib" BINARY_SIGN_TOOL=/data/local/tmp/rustup-patch/binary-sign-tool
export RUSTUP_DIST_SERVER={dist} CARGO_TERM_COLOR=never CARGO_BUILD_JOBS=2
sh rustup-{manage.VERSION}-openharmony-{a.arch}/install-ohos.sh -y --no-modify-path --default-toolchain none --profile minimal
export PATH="$CARGO_HOME/bin:$PATH"
rustup toolchain install 1.99.1 --profile minimal --no-self-update
rustup default 1.99.1
tc="$RUSTUP_HOME/toolchains/1.99.1-{triple}"
test ! -e "$tc/bin/cc"
test ! -e "$tc/bin/ohos-linker"
test ! -e "$tc/lib/ohos-sdk"
echo STOCK_TOOLCHAIN_HAS_NO_HELPER
export LD_LIBRARY_PATH="$tc/lib:{sdk}/lib"
printf 'fn main() {{ println!("STOCK_DIRECT_AUTO_SIGNED_OK"); }}\\n' > hello.rs
"$tc/bin/rustc" hello.rs -C "linker={sdk}/bin/cc" -o evidence/unsigned-direct
rustc hello.rs -o evidence/direct
./evidence/direct
printf '#[unsafe(no_mangle)] pub extern "C" fn answer() -> i32 {{ 42 }}\\n' > answer.rs
rustc --crate-type=cdylib answer.rs -o evidence/libanswer.so
ln -sf cc '{sdk}/bin/cc with spaces'
printf '%s\\n' hello.rs -C 'linker={sdk}/bin/cc with spaces' -o evidence/response > rustc.args
rustc @rustc.args
./evidence/response
export BINARY_SIGN_TOOL=/system/bin/false
if rustc hello.rs -o evidence/denied > denied.log 2>&1; then echo unexpected-signing-success; exit 1; fi
test ! -e evidence/denied
export BINARY_SIGN_TOOL="$root/missing-signer"
if rustc hello.rs -o evidence/missing > missing.log 2>&1; then echo unexpected-missing-signer-success; exit 1; fi
test ! -e evidence/missing
export BINARY_SIGN_TOOL=/data/local/tmp/rustup-patch/binary-sign-tool
printf '%s\\n' '[package]' 'name="unsigned-cache-fixture"' 'version="0.1.0"' 'edition="2024"' > cache/Cargo.toml
printf 'fn main() {{ println!("CACHE_MIGRATED_TO_SELF_SIGNED_OK"); }}\\n' > cache/src/main.rs
cd cache
export RUSTC="$tc/bin/rustc" CARGO_TARGET_DIR="$root/cache-target"
RUSTC_WRAPPER= "$tc/bin/cargo" install --offline --path . --debug --force --root "$root/cache-installed"
cp "$root/cache-installed/bin/unsigned-cache-fixture" "$root/evidence/unsigned-cache"
cargo install --offline --path . --debug --force --root "$root/cache-installed"
"$root/cache-installed/bin/unsigned-cache-fixture"
cd ../project
mkdir -p .cargo
printf %s {wrapper("CONFIG_WRAPPER_CALLED")} > wrapper-config.sh
printf %s {wrapper("ENV_WRAPPER_CALLED")} > wrapper-env.sh
printf %s {wrapper("CLI_WRAPPER_CALLED")} > wrapper-cli.sh
printf %s {wrapper("WORKSPACE_WRAPPER_CALLED")} > wrapper-workspace.sh
printf %s {collector} > signer-collect.sh
printf %s {doc_wrapper} > rustdoc-config.sh
chmod 755 wrapper-*.sh
chmod 755 signer-collect.sh rustdoc-config.sh
printf '%s\\n' '[build]' 'rustc-wrapper="./wrapper-config.sh"' 'rustdoc="./rustdoc-config.sh"' > .cargo/config.toml
export STOCK_WRAPPER_LOG="$root/config-wrapper.log" CARGO_TARGET_DIR="$root/target"
export STOCK_REAL_RUSTDOC="$tc/bin/rustdoc" STOCK_RUSTDOC_LOG="$root/rustdoc-wrapper.log"
export STOCK_SIGNER_LOG="$root/evidence/link-stage.log" STOCK_SIGNED_OUTPUT_DIR="$root/evidence/link-stage"
mkdir -p "$STOCK_SIGNED_OUTPUT_DIR"
export BINARY_SIGN_TOOL="$PWD/signer-collect.sh"
if test -x "$tc/bin/rustdoc"; then
 cargo test --offline -- --test-threads=1
 grep -q RUSTDOC_CONFIG_WRAPPER_CALLED "$STOCK_RUSTDOC_LOG"
 grep -q rustdoctest "$STOCK_SIGNER_LOG"
 RUSTDOC="$tc/bin/rustdoc" cargo test --offline --doc -- --test-threads=1
 cargo doc --offline --no-deps
 mv .cargo/config.toml .cargo/config.saved
 rustup toolchain link no-cargo-proxies "$tc"
 test ! -e "$root/no-proxies-cargo/bin/rustdoc"
 CARGO_HOME="$root/no-proxies-cargo" rustup run no-cargo-proxies cargo test --offline --doc -- --test-threads=1
 mv .cargo/config.saved .cargo/config.toml
 echo RUSTDOC_WITHOUT_CARGO_PROXIES_OK
 echo RUSTDOC_DOCTEST_SIGNING_OK
else
 cargo test --offline --lib --bins -- --test-threads=1
 echo RUSTDOC_NOT_IN_OFFICIAL_PACKAGE
fi
export BINARY_SIGN_TOOL=/data/local/tmp/rustup-patch/binary-sign-tool
grep -q CONFIG_WRAPPER_CALLED "$STOCK_WRAPPER_LOG"
cargo install --offline --path . --debug --force --root "$root/installed-debug"
"$root/installed-debug/bin/ohos-native-fixture"
cargo install --offline --path . --force --root "$root/installed-release" --config 'profile.release.strip="symbols"'
"$root/installed-release/bin/ohos-native-fixture"
sha256sum "$root/installed-release/bin/ohos-native-fixture" > "$root/before-install.sha"
export BINARY_SIGN_TOOL=/system/bin/false
if cargo install --offline --path . --force --root "$root/installed-release" --target-dir "$root/denied-target" > "$root/denied-install.log" 2>&1; then echo unexpected-unsigned-install; exit 1; fi
sha256sum -c "$root/before-install.sha"
export BINARY_SIGN_TOOL=/data/local/tmp/rustup-patch/binary-sign-tool
export STOCK_WRAPPER_LOG="$root/env-wrapper.log"
RUSTC_WRAPPER="$PWD/wrapper-env.sh" RUSTC_WORKSPACE_WRAPPER="$PWD/wrapper-workspace.sh" cargo check --offline --target-dir "$root/target-env"
grep -q ENV_WRAPPER_CALLED "$STOCK_WRAPPER_LOG"
grep -q WORKSPACE_WRAPPER_CALLED "$STOCK_WRAPPER_LOG"
export STOCK_WRAPPER_LOG="$root/cli-wrapper.log"
printf '%s\\n' '[build]' "rustc-wrapper=\\"$PWD/wrapper-cli.sh\\"" > cli.toml
cargo check --offline --target-dir "$root/target-cli" --config "$PWD/cli.toml"
grep -q CLI_WRAPPER_CALLED "$STOCK_WRAPPER_LOG"
rustup component add clippy rustfmt
export STOCK_WRAPPER_LOG="$root/clippy-wrapper.log"
cargo clippy --offline --target-dir "$root/target-clippy" -- -D warnings
grep -q CONFIG_WRAPPER_CALLED "$STOCK_WRAPPER_LOG"
cargo fmt -- --check
cd "$root"
{cross}
echo STOCK_TOOLCHAIN_AUTO_SIGNING_OK
tar -czf evidence.tar.gz evidence target target-env target-cli target-clippy cache-target cache-installed/bin installed-debug/bin installed-release/bin
rustup self uninstall -y
test ! -e "$RUSTUP_HOME"
echo STOCK_TOOLCHAIN_OWNED_RUNTIME_REMOVED
"""
try:
    output = qemu.shell(c, script, timeout=2400)
except Exception:
    failed = c.work / a.arch / "last-shell-error.log"
    if failed.exists():
        (work / "failed.log").write_text(failed.read_text())
    raise
log = r / "docs/test-results" / (case + ".log")
log.write_text(output)
assert (
    "STOCK_TOOLCHAIN_AUTO_SIGNING_OK" in output
    and "STOCK_TOOLCHAIN_OWNED_RUNTIME_REMOVED" in output
)
evidence = work / "evidence.tar.gz"
qemu.hdc(c, "file", "recv", g + "/evidence.tar.gz", evidence)
signed = {}
unsigned = []
control_hashes = set()
stale_controls = []
with tarfile.open(evidence) as tf:
    for member in tf:
        if not member.isfile():
            continue
        data = tf.extractfile(member).read()
        if data[:4] != b"\x7fELF" or int.from_bytes(data[16:18], "little") not in (
            2,
            3,
        ):
            continue
        signature = codesign(data)
        if member.name.startswith("evidence/unsigned-"):
            assert signature is None, member.name
            unsigned.append(member.name)
            control_hashes.add(hashlib.sha256(data).hexdigest())
        else:
            if signature is None and hashlib.sha256(data).hexdigest() in control_hashes:
                stale_controls.append(member.name)
                continue
            assert signature, member.name
            signed[member.name] = dict(
                sha256=hashlib.sha256(data).hexdigest(),
                codesign_sha256=hashlib.sha256(signature).hexdigest(),
                machine=int.from_bytes(data[18:20], "little"),
            )
assert len(unsigned) == 2
for name in [
    "cache-installed/bin/unsigned-cache-fixture",
    "installed-debug/bin/ohos-native-fixture",
    "installed-release/bin/ohos-native-fixture",
]:
    assert name in signed
assert any("libohos_native_macro" in name for name in signed)
if cross:
    for target in ["armv7-unknown-linux-ohos", "x86_64-unknown-linux-ohos"]:
        assert "evidence/cross-" + target in signed
record = dict(
    status="passed",
    arch=a.arch,
    source=a.source,
    source_description=(
        "official upstream rustup distribution"
        if a.source == "official"
        else "unaugmented pristine-source compiler/Cargo/std component archives"
    ),
    toolchain_helper_files_present=False,
    **input_hashes,
    signed_files=signed,
    unsigned_controls=unsigned,
    pre_policy_cache_copies=stale_controls,
    doctest_self_signing="RUSTDOC_DOCTEST_SIGNING_OK" in output,
    evidence_sha256=manage.digest(evidence),
    log_sha256=manage.digest(log),
    cross_std_targets=bool(cross),
    qemu=state,
    tested_at=datetime.now(timezone.utc).isoformat(),
    scope="no toolchain helper; Rustup-owned compiler/linker proxies; direct compiler, explicit/linker paths with spaces, compiler argfile; unsigned cache migration; absolute RUSTC; config/env/CLI/workspace wrapper chaining; proc macro/build script/tests; configured and explicit rustdoc with collected doctest ELF when available; debug and stripped-release Cargo install; failed signer cleanup and installed binary preservation; Clippy/fmt; runtime removed on self-uninstall",
)
assert input_hashes == {
    key: manage.digest(path) for key, path in input_files.items()
}, "test inputs changed during the native run"
(r / "docs/test-results" / (case + ".json")).write_text(
    json.dumps(record, indent=2) + "\n"
)
print(case + f": {len(signed)} self-signed ELF files; two unsigned controls verified")
