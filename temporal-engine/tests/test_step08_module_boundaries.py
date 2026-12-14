"""STEP08 structural audits (STEP08-D9 §3.4): import direction + orphans.

AST-based, never text-based: ``corrections.py`` legitimately names
``temporal_engine.amendments`` in its provenance docstring, which a text
scan would false-positive on.

Declared static limits: dynamic imports with computed names,
``importlib.import_module``/``__import__`` with a non-literal argument,
``exec``/``eval``, monkeypatching, variable module aliasing, string-keyed
registries and module ``getattr`` with a computed name are invisible to
these tests; ``__all__`` is treated as public API, not as a reference.
No overclaim: these audits pin the literal forms only.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"

MOVED = (
    "REPLAY_EPOCH",
    "Conflict",
    "Correction",
    "CorrectionResolution",
    "effective_order_date",
    "operation_sort_key",
    "_CORRECTION_FIELDS",
    "_OPERATION_FIELD_NAMES",
    "_field_str",
    "_correction_sort_key",
    "_operation_recorded_at",
    "_operation_dedup_key",
    "_merge_correction",
    "apply_corrections",
    "resolve_corrections",
    "correct_operation",
    "_op_evidence",
)

# Symbols that stay in temporal.py and must not be redefined by corrections.
STAYS_IN_TEMPORAL = (
    "is_known",
    "MIN_TRANSACTION_TIME",
    "ensure_system_time",
    "known_date",
    "unknown_date",
    "not_applicable_date",
    "normalize_text",
)

# Pre-existing dead constants in amendments.py (STEP08-D9 §3.1/§3.4): the
# exact non-public orphan baseline.  Adding a legitimately dead helper in
# amendments will fail this assertion and force an explicit baseline update.
ORPHAN_BASELINE = {"_NON_TEXT", "_CORRECT_EFFECTIVE_FROM"}


def _parse(name: str) -> ast.Module:
    return ast.parse((SRC / name).read_text(encoding="utf-8"))


def _module_defs(tree: ast.Module) -> dict[str, ast.AST]:
    """Module-level def/class/assignment names mapped to their nodes."""
    out: dict[str, ast.AST] = {}
    for node in tree.body:
        names: list[str] = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        for name in names:
            out[name] = node
    return out


def _all_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ):
            if isinstance(node.value, (ast.List, ast.Tuple)):
                for elt in node.value.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        names.add(elt.value)
    return names


def _direction_hits(tree: ast.Module, banned: tuple[str, ...], filename: str) -> list[str]:
    """Every literal form of importing/reaching a banned module."""
    hits: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                if alias.name == "*" and (
                    any(module.endswith(b) for b in banned)
                    or any(module.endswith(b) for b in ("amendments", "corrections"))
                ):
                    hits.append(f"{filename}:{node.lineno}: import * from {module!r}")
                if any(module.endswith(b) for b in banned):
                    hits.append(f"{filename}:{node.lineno}: from {module} import {alias.name}")
                elif any(alias.name.endswith(b) for b in banned):
                    hits.append(f"{filename}:{node.lineno}: from {module} import {alias.name}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if any(alias.name.endswith(b) for b in banned):
                    hits.append(f"{filename}:{node.lineno}: import {alias.name}")
        elif isinstance(node, ast.Attribute):
            if node.attr in banned:
                hits.append(f"{filename}:{node.lineno}: .{node.attr} attribute")
        elif isinstance(node, ast.Call):
            func = node.func
            # getattr(<name>, "amendments"|"corrections")
            if (
                isinstance(func, ast.Name)
                and func.id == "getattr"
                and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and isinstance(node.args[1].value, str)
                and node.args[1].value in banned
            ):
                hits.append(f"{filename}:{node.lineno}: getattr(..., {node.args[1].value!r})")
            # importlib.import_module("...amendments") / __import__("...amendments")
            is_dynamic_import = (
                isinstance(func, ast.Attribute) and func.attr == "import_module"
            ) or (isinstance(func, ast.Name) and func.id == "__import__")
            if (
                is_dynamic_import
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and any(node.args[0].value.endswith(b) for b in banned)
            ):
                hits.append(
                    f"{filename}:{node.lineno}: dynamic import of {node.args[0].value!r}"
                )
    return hits


class Step08LegacyExports(unittest.TestCase):
    """PR #3 review item 2: the nine legacy names are back on the public
    surface of ``amendments``, and the three correction names that were
    only ever re-exported by accident are importable again.

    ``__all__`` is this module's public API (STEP08 treats it as such), so a
    name that leaves it silently is a breaking change nobody recorded.
    ``CorrectionResolution``, ``resolve_corrections`` and
    ``correct_operation`` were not even imported, so
    ``from temporal_engine.amendments import correct_operation`` raised
    ImportError rather than returning the corrections object.
    """

    LEGACY = (
        "Conflict",
        "Correction",
        "CorrectionResolution",
        "REPLAY_EPOCH",
        "apply_corrections",
        "resolve_corrections",
        "correct_operation",
        "operation_sort_key",
        "effective_order_date",
    )

    def test_the_nine_legacy_names_are_public_and_resolve(self) -> None:
        import temporal_engine.amendments as amendments

        public = _all_names(_parse("amendments.py"))
        for name in self.LEGACY:
            with self.subTest(legacy_export=name):
                self.assertIn(name, public)
                self.assertTrue(hasattr(amendments, name), name)

    def test_the_three_correction_names_import_from_amendments(self) -> None:
        from temporal_engine.amendments import (
            CorrectionResolution,
            correct_operation,
            resolve_corrections,
        )
        import temporal_engine.corrections as corrections

        self.assertIs(CorrectionResolution, corrections.CorrectionResolution)
        self.assertIs(resolve_corrections, corrections.resolve_corrections)
        self.assertIs(correct_operation, corrections.correct_operation)


class Step08ModuleBoundaries(unittest.TestCase):
    def test_import_direction_is_acyclic(self) -> None:
        corrections = _parse("corrections.py")
        temporal = _parse("temporal.py")
        hits = _direction_hits(corrections, ("amendments",), "corrections.py")
        hits += _direction_hits(temporal, ("corrections", "amendments"), "temporal.py")
        self.assertEqual(hits, [])

    def test_moved_symbols_are_not_orphaned(self) -> None:
        amendments = _parse("amendments.py")
        corrections = _parse("corrections.py")
        amendments_defs = _module_defs(amendments)
        corrections_defs = _module_defs(corrections)

        for name in MOVED:
            with self.subTest(moved_symbol=name):
                self.assertNotIn(name, amendments_defs)
        for name in STAYS_IN_TEMPORAL:
            with self.subTest(stays_in_temporal=name):
                self.assertNotIn(name, corrections_defs)

        # Orphan scan over amendments module-level def/class/assignment
        # nodes: zero Name-load references outside its own span and not
        # listed in __all__ is an orphan.  The non-public orphan set must
        # be exactly the recorded baseline.
        refs: dict[str, list[int]] = {}
        for node in ast.walk(amendments):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                refs.setdefault(node.id, []).append(node.lineno)
        public = _all_names(amendments)
        orphans = set()
        for name, node in amendments_defs.items():
            if name == "__all__" or name in public:
                continue
            own = range(node.lineno, (node.end_lineno or node.lineno) + 1)
            outside = [ln for ln in refs.get(name, []) if ln not in own]
            if not outside:
                orphans.add(name)
        self.assertEqual(orphans, ORPHAN_BASELINE)


if __name__ == "__main__":
    unittest.main()
