"""STEP06-D7 Q5: AST caller audit for ``commencement_of`` (synthetic only).

The only production call site is the replay wiring in ``amendments.py``;
the gate does not cover new callers, so this recursive AST scan of
``src/temporal_engine/**/*.py`` plus one explicit allowlist entry
(file, line, callee, reason) is the guard (STEP06_DIRECTOR_DECISION
§3.5).  Covered forms: bare ``Name``, alias (``from .amendments import
commencement_of as _co``; the module is matched with
``module.endswith("amendments")`` so the absolute form is covered too),
``Attribute`` (``am.commencement_of``), and literal
``getattr(am, "commencement_of")``.  ``import *`` from an amendments
module is a hard error.  Documented limits, pinned non-detection by a
test: assignment alias (``f = commencement_of``), variable ``getattr``,
and wrapper indirection in another module.

The line integer below is the exact post-edit call line, recomputed with
``grep -n "res = commencement_of("`` after this slice's source edits and
written in the same change; never copy it from the decision document.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

CANONICAL = "commencement_of"

ALLOWED: tuple[tuple[str, int, str, str], ...] = (
    (
        "amendments.py",
        2023,
        "commencement_of",
        "replay wiring: the only production call site; the gate does not cover new callers",
    ),
)


def _scan(filename: str, source: str) -> tuple[list[tuple[str, int, str]], list[str]]:
    """Return (call sites as (file, line, callee), hard errors) for one source."""
    tree = ast.parse(source)
    aliases: set[str] = set()
    module_aliases: set[str] = set()
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.endswith("amendments"):
                for alias in node.names:
                    if alias.name == "*":
                        errors.append(
                            f"{filename}:{node.lineno}: import * from an amendments "
                            "module is a hard error: the binding cannot be audited"
                        )
                    elif alias.name == CANONICAL:
                        aliases.add(alias.asname or alias.name)
            if module == "temporal_engine":
                for alias in node.names:
                    if alias.name == "amendments" and alias.asname:
                        module_aliases.add(alias.asname)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.endswith("amendments") or alias.name == "temporal_engine":
                    module_aliases.add(alias.asname or alias.name.split(".")[0])
    sites: list[tuple[str, int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            if func.id == CANONICAL or func.id in aliases:
                sites.append((filename, node.lineno, CANONICAL))
        elif isinstance(func, ast.Attribute):
            if func.attr == CANONICAL:
                sites.append((filename, node.lineno, CANONICAL))
        elif (
            isinstance(func, ast.Call)
            and isinstance(func.func, ast.Name)
            and func.func.id == "getattr"
            and len(func.args) >= 2
            and isinstance(func.args[0], ast.Name)
            and func.args[0].id in module_aliases
            and isinstance(func.args[1], ast.Constant)
            and func.args[1].value == CANONICAL
        ):
            sites.append((filename, node.lineno, CANONICAL))
    return sites, errors


def _audit(
    sources: dict[str, str],
    allowed: tuple[tuple[str, int, str, str], ...],
) -> list[str]:
    errors: list[str] = []
    seen: set[tuple[str, int, str, str]] = set()
    for entry in allowed:
        if entry in seen:
            errors.append(f"duplicate allowlist entry: {entry!r}")
        seen.add(entry)
    for filename, line, callee, reason in allowed:
        if not reason.strip():
            errors.append(
                f"{filename}:{line}: allowlist entry for {callee} has an empty "
                "reason; a reason is required"
            )
    sites: list[tuple[str, int, str]] = []
    for filename in sorted(sources):
        file_sites, hard_errors = _scan(filename, sources[filename])
        sites.extend(file_sites)
        errors.extend(hard_errors)
    allowed_sites = {(f, ln, c) for f, ln, c, _r in allowed}
    for filename, line, _callee in sites:
        if (filename, line, _callee) not in allowed_sites:
            errors.append(
                f"{filename}:{line}: call to commencement_of is not allowlisted"
            )
    site_set = set(sites)
    for filename, line, callee, reason in allowed:
        if (filename, line, callee) not in site_set:
            errors.append(
                f"{filename}:{line}: stale allowlist entry for {callee} "
                f"({reason}): no matching call site; the line moved and "
                "must be updated in the same commit"
            )
    return errors


def repo_sources() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*.py"))
    }


def _one_call_source() -> dict[str, str]:
    return {
        "amendments.py": "def g():\n    return commencement_of('p1')\n"
    }


class Step06CallerAudit(unittest.TestCase):
    def test_repo_call_sites_match_allowlist(self) -> None:
        self.assertEqual(_audit(repo_sources(), ALLOWED), [])

    def test_unlisted_name_call_is_reported(self) -> None:
        sources = {
            "query.py": (
                "from .amendments import commencement_of\n"
                "def f():\n"
                "    return commencement_of('p1')\n"
            )
        }
        self.assertEqual(
            _audit(sources, ()),
            ["query.py:3: call to commencement_of is not allowlisted"],
        )

    def test_aliased_import_call_is_reported(self) -> None:
        sources = {
            "probe.py": "from .amendments import commencement_of as _co\n_co('p1')\n"
        }
        self.assertEqual(
            _audit(sources, ()),
            ["probe.py:2: call to commencement_of is not allowlisted"],
        )

    def test_attribute_call_is_reported(self) -> None:
        sources = {
            "probe.py": "import temporal_engine.amendments as am\nam.commencement_of('p1')\n"
        }
        self.assertEqual(
            _audit(sources, ()),
            ["probe.py:2: call to commencement_of is not allowlisted"],
        )

    def test_literal_getattr_call_is_reported(self) -> None:
        sources = {
            "probe.py": (
                "import temporal_engine.amendments as am\n"
                'getattr(am, "commencement_of")("p1")\n'
            )
        }
        self.assertEqual(
            _audit(sources, ()),
            ["probe.py:2: call to commencement_of is not allowlisted"],
        )

    def test_stale_allowlist_entry_fails(self) -> None:
        with self.subTest(case="stale"):
            errors = _audit(
                _one_call_source(),
                (("amendments.py", 99, "commencement_of", "replay wiring"),),
            )
            self.assertTrue(
                any(
                    "stale allowlist entry" in e
                    and "amendments.py:99" in e
                    and "commencement_of" in e
                    and "line moved" in e
                    and "same commit" in e
                    for e in errors
                ),
                errors,
            )
        with self.subTest(case="duplicate"):
            entry = ("amendments.py", 2, "commencement_of", "replay wiring")
            errors = _audit(_one_call_source(), (entry, entry))
            self.assertTrue(any("duplicate allowlist entry" in e for e in errors), errors)
        with self.subTest(case="empty_reason"):
            errors = _audit(
                _one_call_source(),
                (("amendments.py", 2, "commencement_of", ""),),
            )
            self.assertTrue(any("empty reason" in e for e in errors), errors)

    def test_star_import_is_a_hard_error_and_limits_are_pinned(self) -> None:
        with self.subTest(case="star_import"):
            errors = _audit(
                {"probe.py": "from temporal_engine.amendments import *\n"}, ()
            )
            self.assertTrue(any("import *" in e for e in errors), errors)
        with self.subTest(case="assignment_alias_limit"):
            sources = {
                "probe.py": (
                    "from .amendments import commencement_of\n"
                    "f = commencement_of\n"
                    "f('p1')\n"
                )
            }
            self.assertEqual(_audit(sources, ()), [])
        with self.subTest(case="variable_getattr_limit"):
            sources = {
                "probe.py": (
                    "import temporal_engine.amendments as am\n"
                    "getattr(am, name)('p1')\n"
                )
            }
            self.assertEqual(_audit(sources, ()), [])
        with self.subTest(case="wrapper_limit"):
            sources = {"probe.py": "from elsewhere import wrap\nwrap('p1')\n"}
            self.assertEqual(_audit(sources, ()), [])


if __name__ == "__main__":
    unittest.main()
