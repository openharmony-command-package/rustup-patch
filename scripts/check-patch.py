#!/usr/bin/env python3
import json
import subprocess
import tempfile
from pathlib import Path
import manage

manage.source_check()
with tempfile.TemporaryDirectory(
    prefix="patch-check-", dir=manage.ROOT / ".work"
) as tmp:
    worktree = Path(tmp) / "source"
    subprocess.run(
        [
            "git",
            "-C",
            manage.SOURCE,
            "worktree",
            "add",
            "--detach",
            worktree,
            manage.LOCK["upstream"]["commit"],
        ],
        check=True,
    )
    try:
        subprocess.run(
            ["git", "-C", worktree, "apply", "--check", manage.PATCH], check=True
        )
        subprocess.run(["git", "-C", worktree, "apply", manage.PATCH], check=True)
        assert (
            subprocess.check_output(["git", "-C", worktree, "diff", "--binary"])
            == manage.PATCH.read_bytes()
        )
        report = dict(
            status="passed",
            upstream=manage.LOCK["upstream"],
            patch_sha256=manage.digest(manage.PATCH),
            scope="clean detached upstream checkout, git apply --check, exact applied diff",
        )
        (manage.ROOT / "docs/test-results/patch-application.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )
        print(json.dumps(report, indent=2))
    finally:
        subprocess.run(
            ["git", "-C", manage.SOURCE, "worktree", "remove", "--force", worktree],
            check=True,
        )
manage.source_check()
