"""The tools must not act on an argument they do not understand.

Found by running them: `folder_readmes.py --help` wrote 493 folder pages,
`doc_figures.py --help` ran its rewrite and `verify.py --help` ran a 200-commit
check and wrote a checkpoint into the git directory. None of the three had an
argument parser, so every argument ran the default action, which was a write.

These tests are about the exit status and the tree, not about argparse: what
matters is that asking for help, or passing nonsense, or passing nothing, does
not modify a single byte of the checkout.

That includes the git directory. The first version of these tests hashed the
worktree and skipped `.git`, to avoid hashing 678 MB of packfiles, and `.git` is
exactly where `verify.py` wrote: its `--help` ran a check and stored a
checkpoint in `.git/global-law-verify/`. The test passed against the defect it
was written for. `_git_dir_state` and `_checkpoint_bytes` below close that hole,
and `_tree_hash` says in its own comment why it skips .git and what covers it.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ["tools/folder_readmes.py", "tools/doc_figures.py", "tools/verify.py"]


def _tree_hash() -> str:
    """Every file in the checkout except the git directory.

    .git is skipped because it holds 678 MB of packfiles here. That exclusion is
    why the first version of this test could not see `verify.py --help` writing a
    checkpoint: the write landed inside the one directory the hash ignored.
    `_git_dir_state` and `_checkpoint_bytes` cover that side, and the assertion
    that uses them names the file rather than a hash, so a failure says what
    appeared.
    """

    digest = hashlib.sha256()
    for path in sorted(p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts):
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _git_dir_state() -> dict[str, tuple[int, int]]:
    """Every file under .git as (size, mtime in ns): enough to catch a write, cheap to take.

    Hashing the packs twice would cost seconds and tell us nothing more about
    whether a tool wrote something.
    """

    git_dir = ROOT / ".git"
    if not git_dir.is_dir():
        return {}
    state: dict[str, tuple[int, int]] = {}
    for path in git_dir.rglob("*"):
        if path.is_file():
            stat = path.stat()
            state[str(path.relative_to(ROOT))] = (stat.st_size, stat.st_mtime_ns)
    return state


def _checkpoint_bytes() -> dict[str, str] | None:
    """What verify.py's checkpoint looks like now, byte for byte, or None if there is none."""

    checkpoint = ROOT / ".git" / "global-law-verify"
    if not checkpoint.exists():
        return None
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(checkpoint.rglob("*"))
        if path.is_file()
    }


def _run(tool: str, *args: str) -> int:
    return subprocess.run(
        [sys.executable, tool, *args], cwd=str(ROOT), capture_output=True, text=True
    ).returncode


def test_no_tool_writes_when_asked_for_help_or_nonsense_or_nothing() -> None:
    before = _tree_hash()
    git_before = _git_dir_state()
    checkpoint_before = _checkpoint_bytes()

    for tool in TOOLS:
        assert _run(tool, "--help") == 0, tool            # usage, and no action
        assert _run(tool, "--not-a-flag") == 2, tool      # usage, and no action
        assert _run(tool) == 2, tool                      # usage, and no action

    assert _tree_hash() == before, "a tool modified the worktree without being asked to"

    after = _git_dir_state()
    appeared = sorted(set(after) - set(git_before))
    changed = sorted(k for k in after if k in git_before and after[k] != git_before[k])
    assert not appeared, f"a tool wrote inside .git without being asked to: {appeared}"
    assert not changed, f"a tool rewrote files inside .git without being asked to: {changed}"

    assert _checkpoint_bytes() == checkpoint_before, (
        "verify.py wrote or changed its checkpoint in .git/global-law-verify/ without being asked to"
    )


def test_check_corpus_exit_status_follows_its_verdict() -> None:
    """A caller wiring this into a gate must not pass on a FAIL.

    The audit first reported that it exited 0 while printing FAIL; that reading
    came from piping through `head`, and the exit status was already 1. The
    behaviour is pinned here so it cannot drift into the shape that was reported.
    """

    corpus = ROOT / "andorra/national/acts"
    if not corpus.exists():
        return  # a clone without that corpus checked out has nothing to check
    done = subprocess.run(
        [sys.executable, "tools/check_corpus.py", "andorra/national/acts"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    if "FAIL" in done.stdout:
        assert done.returncode != 0, done.stdout
