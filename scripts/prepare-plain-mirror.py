#!/usr/bin/env python3
import json
import shutil
import tomllib
from pathlib import Path
import manage

r = manage.ROOT
rust = r.parent / "rust-patch"
root = r / ".work/plain-mirror"
dist = root / "dist"
release = dist / "2026-10-15"
release.mkdir(parents=True, exist_ok=True)
manifest = tomllib.loads(
    (rust / "dist/rust-dist-1.99.1/dist/channel-rust-stable.toml.in").read_text()
)
records = {}
names = {
    "rustfmt": "rustfmt-preview",
    "clippy": "clippy-preview",
    "rust-analyzer": "rust-analyzer-preview",
}
for arch, triple in manage.TARGETS.items():
    build = json.loads((rust / f".work/build-{arch}.json").read_text())
    for component, record in build["components"].items():
        source = rust / record["file"]
        assert manage.digest(source) == record["sha256"]
        target = release / source.name
        target.unlink(missing_ok=True)
        target.symlink_to(source)
        package = manifest["pkg"][names.get(component, component)]["target"][triple]
        package["url"] = "http://10.0.2.2:18895/dist/2026-10-15/" + source.name
        package["hash"] = record["sha256"]
        records[source.name] = dict(
            source=str(source), sha256=record["sha256"], augmented=False
        )
    combined_name = f"rust-1.99.1-{triple}.tar.gz"
    combined = release / combined_name
    combined.unlink(missing_ok=True)
    combined.symlink_to(rust / "dist/rust-dist-1.99.1/dist/2026-10-15" / combined_name)
    manifest["pkg"]["rust"]["target"][triple]["url"] = (
        "http://10.0.2.2:18895/dist/2026-10-15/" + combined_name
    )
source = next(
    (rust / "dist/rust-dist-1.99.1/dist/2026-10-15").glob("rust-src-*.tar.xz")
)
target = release / source.name
target.unlink(missing_ok=True)
target.symlink_to(source)
manifest["pkg"]["rust-src"]["target"]["*"]["xz_url"] = (
    "http://10.0.2.2:18895/dist/2026-10-15/" + source.name
)


def value(x):
    if isinstance(x, str):
        return json.dumps(x)
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, list):
        return "[" + ", ".join(value(y) for y in x) + "]"
    if isinstance(x, dict):
        return (
            "{" + ", ".join(json.dumps(k) + "=" + value(v) for k, v in x.items()) + "}"
        )
    raise TypeError(x)


def table(data, path=()):
    text = "\n[" + ".".join(json.dumps(x) for x in path) + "]\n" if path else ""
    text += "".join(
        json.dumps(k) + "=" + value(v) + "\n"
        for k, v in data.items()
        if not isinstance(v, dict)
    )
    text += "".join(
        table(v, (*path, k)) for k, v in data.items() if isinstance(v, dict)
    )
    return text


text = table(manifest)
tomllib.loads(text)
for name in ["channel-rust-stable.toml", "channel-rust-1.99.1.toml"]:
    path = dist / name
    path.write_text(text)
    (dist / (name + ".sha256")).write_text(manage.digest(path) + "  " + name + "\n")
(root / "PLAIN-COMPONENTS.json").write_text(json.dumps(records, indent=2) + "\n")
print(root)
