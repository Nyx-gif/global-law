"""The tools must not act on an argument they do not understand.

Found by running them: `folder_readmes.py --help` wrote 493 folder pages,
`doc_figures.py --help` ran its rewrite and `verify.py --help` ran a 200-commit
check and wrote a checkpoint into the git directory. None of the three had an
argument parser, so every argument ran the default action, which was a write.

These tests are about the exit status and the tree, not about argparse: what
matters is that asking for help, or passing nonsense, or passing nothing, does
not modify a single byte of the checkout.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ["tools/folder_readmes.py", "tools/doc_figures.py", "tools/verify.py"]


def _tree_hash() -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts):
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _run(tool: str, *args: str) -> int:
    return subprocess.run(
        [sys.executable, tool, *args], cwd=str(ROOT), capture_output=True, text=True
    ).returncode


def test_no_tool_writes_when_asked_for_help_or_nonsense_or_nothing() -> None:
    before = _tree_hash()
    for tool in TOOLS:
        assert _run(tool, "--help") == 0, tool            # usage, and no action
        assert _run(tool, "--not-a-flag") == 2, tool      # usage, and no action
        assert _run(tool) == 2, tool                      # usage, and no action
    assert _tree_hash() == before, "a tool modified the tree without being asked to"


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
