"""Phase 1 (TASK 003-A final closure): retention policy consistency.

Retention is configurable; NOTHING is auto-deleted; missing/unspecified
policy can never authorize deletion; Legal Hold always wins; only an explicit
RETAIN_UNTIL rule whose date has passed yields ELIGIBLE_FOR_AUTHORIZED_DELETION
(a decision state, not an executed deletion); no unconditional permanent
retention; no silent claim that the owner approved indefinite retention for
every record class.  Synthetic only.
"""
from __future__ import annotations

import unittest
from datetime import date

from temporal_engine.domain import (
    DEFAULT_RETENTION_POLICY,
    DEFAULT_VARIANT_KIND,
    RetentionAction,
    RetentionClass,
    RetentionMode,
    RetentionPolicy,
    RetentionRule,
)

ALL_CLASSES = list(RetentionClass)
NOW = date(2026, 1, 1)


class EachClassTests(unittest.TestCase):
    def test_each_class_is_retained_by_default(self) -> None:
        for cls in ALL_CLASSES:
            self.assertEqual(
                DEFAULT_RETENTION_POLICY.action_for(cls, as_of=NOW),
                RetentionAction.RETAIN,
                cls.value,
            )
            self.assertEqual(
                DEFAULT_RETENTION_POLICY.action_for(cls, as_of=date(2099, 1, 1)),
                RetentionAction.RETAIN,
                cls.value,
            )

    def test_default_policy_is_not_a_universal_indefinite_claim(self) -> None:
        # Only ORIGINAL (recorded OD-RET-001) + EVIDENCE + AUDIT are explicit;
        # DERIVED / CORRECTION have no rule (conservative retention).
        ruled = {r.retention_class for r in DEFAULT_RETENTION_POLICY.rules}
        self.assertEqual(
            ruled,
            {RetentionClass.ORIGINAL, RetentionClass.EVIDENCE, RetentionClass.AUDIT},
        )
        self.assertNotIn(RetentionClass.DERIVED, ruled)
        self.assertNotIn(RetentionClass.CORRECTION, ruled)
        self.assertNotEqual(DEFAULT_RETENTION_POLICY.policy_id, "default-indefinite-retention")
        self.assertEqual(DEFAULT_RETENTION_POLICY.policy_id, "default-no-automatic-deletion")

    def test_default_variant_kind_is_label_not_retention_grant(self) -> None:
        self.assertEqual(DEFAULT_VARIANT_KIND, "RETAIN_INDEFINITE")


class MissingRuleTests(unittest.TestCase):
    def test_missing_policy_rules_retain_conservatively(self) -> None:
        policy = RetentionPolicy(policy_id="empty")
        for cls in ALL_CLASSES:
            self.assertEqual(
                policy.action_for(cls, as_of=date(2099, 1, 1)),
                RetentionAction.RETAIN,
                cls.value,
            )

    def test_missing_class_rule_in_partial_policy_retains(self) -> None:
        policy = RetentionPolicy(
            policy_id="partial",
            rules=(RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),),
        )
        self.assertEqual(
            policy.action_for(RetentionClass.ORIGINAL, as_of=date(2099, 1, 1)),
            RetentionAction.RETAIN,
        )

    def test_unspecified_mode_retains_and_cannot_authorize_deletion(self) -> None:
        policy = RetentionPolicy(
            policy_id="unspecified",
            rules=(RetentionRule(RetentionClass.DERIVED, RetentionMode.UNSPECIFIED),),
        )
        self.assertEqual(
            policy.action_for(RetentionClass.DERIVED, as_of=date(2099, 1, 1)),
            RetentionAction.RETAIN,
        )

    def test_rule_mode_default_is_unspecified(self) -> None:
        self.assertEqual(RetentionRule(RetentionClass.ORIGINAL).mode, RetentionMode.UNSPECIFIED)

    def test_missing_information_never_authorizes_deletion(self) -> None:
        for policy in (
            RetentionPolicy(policy_id="empty"),
            RetentionPolicy(policy_id="u", rules=(RetentionRule(RetentionClass.ORIGINAL, RetentionMode.UNSPECIFIED),)),
        ):
            for cls in ALL_CLASSES:
                self.assertNotEqual(
                    policy.action_for(cls, as_of=date(2099, 1, 1)),
                    RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION,
                )


class RetainModesTests(unittest.TestCase):
    def test_retain_indefinite_retains(self) -> None:
        policy = RetentionPolicy(
            policy_id="x",
            rules=(RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_INDEFINITE),),
        )
        self.assertEqual(policy.action_for(RetentionClass.ORIGINAL, as_of=date(2099, 1, 1)), RetentionAction.RETAIN)

    def test_explicit_retain_until_future_retains(self) -> None:
        policy = RetentionPolicy(
            policy_id="x",
            rules=(RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL, retain_until=date(2030, 1, 1)),),
        )
        self.assertEqual(policy.action_for(RetentionClass.DERIVED, as_of=date(2029, 12, 31)), RetentionAction.RETAIN)
        self.assertEqual(policy.action_for(RetentionClass.DERIVED, as_of=date(2030, 1, 1)), RetentionAction.RETAIN)  # boundary retains

    def test_expired_retain_until_is_eligible_for_authorized_deletion_only(self) -> None:
        policy = RetentionPolicy(
            policy_id="x",
            rules=(RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),),
        )
        action = policy.action_for(RetentionClass.DERIVED, as_of=date(2026, 1, 1))
        self.assertEqual(action, RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION)
        # ...and that is ALL it is: no deletion API exists on the policy.
        self.assertFalse(hasattr(policy, "delete"))
        self.assertFalse(hasattr(policy, "execute_deletion"))
        self.assertFalse(hasattr(policy, "purge"))
        self.assertEqual({a for a in RetentionAction}, {RetentionAction.RETAIN, RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION})


class LegalHoldTests(unittest.TestCase):
    def test_policy_wide_legal_hold_overrides_everything(self) -> None:
        policy = RetentionPolicy(
            policy_id="held",
            rules=(RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),),
            legal_hold=True,
        )
        for cls in ALL_CLASSES:
            self.assertEqual(policy.action_for(cls, as_of=date(2099, 1, 1)), RetentionAction.RETAIN, cls.value)

    def test_per_class_legal_hold_overrides_expiry(self) -> None:
        policy = RetentionPolicy(
            policy_id="held",
            rules=(
                RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),
                RetentionRule(RetentionClass.EVIDENCE, RetentionMode.LEGAL_HOLD),
            ),
        )
        self.assertEqual(policy.action_for(RetentionClass.DERIVED, as_of=date(2099, 1, 1)), RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION)
        self.assertEqual(policy.action_for(RetentionClass.EVIDENCE, as_of=date(2099, 1, 1)), RetentionAction.RETAIN)
        self.assertEqual(
            policy.action_for(RetentionClass.DERIVED, as_of=date(2099, 1, 1), hold_classes=frozenset({RetentionClass.DERIVED})),
            RetentionAction.RETAIN,
        )

    def test_hold_classes_argument_wins(self) -> None:
        policy = RetentionPolicy(
            policy_id="x",
            rules=(RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),),
        )
        self.assertEqual(
            policy.action_for(RetentionClass.ORIGINAL, as_of=date(2099, 1, 1), hold_classes=frozenset({RetentionClass.ORIGINAL})),
            RetentionAction.RETAIN,
        )


class InvalidConfigTests(unittest.TestCase):
    def test_retain_until_requires_date(self) -> None:
        with self.assertRaises(ValueError):
            RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL)

    def test_retain_until_date_only_for_retain_until(self) -> None:
        for mode in (RetentionMode.UNSPECIFIED, RetentionMode.RETAIN_INDEFINITE, RetentionMode.LEGAL_HOLD):
            with self.assertRaises(ValueError, msg=mode.value):
                RetentionRule(RetentionClass.DERIVED, mode, retain_until=date(2030, 1, 1))

    def test_unknown_mode_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RetentionRule(RetentionClass.ORIGINAL, "FOREVER_AND_EVER")  # type: ignore[arg-type]

    def test_duplicate_class_rules_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RetentionPolicy(
                policy_id="dup",
                rules=(
                    RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_INDEFINITE),
                    RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_INDEFINITE),
                ),
            )

    def test_blank_policy_id_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RetentionPolicy(policy_id=" ")


class ConsistencyTests(unittest.TestCase):
    def test_no_unconditional_permanent_retention_literal(self) -> None:
        from pathlib import Path
        src = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
        for name in ("domain.py", "amendments.py"):
            text = (src / name).read_text(encoding="utf-8")
            self.assertNotIn("variant_kind=\"permanent\"", text)
            self.assertNotIn("DEFAULT 'permanent'", text.upper().replace("'", "'"))

    def test_no_owner_approved_universal_indefinite_claim(self) -> None:
        from pathlib import Path
        domain = (Path(__file__).resolve().parents[1] / "src" / "temporal_engine" / "domain.py").read_text(encoding="utf-8")
        self.assertNotIn("default-indefinite-retention", domain)
        self.assertNotIn("Evidence and audit classes are retained indefinitely unless", domain)
        # default policy does not assign indefinite retention to every class
        indefinite = {r.retention_class for r in DEFAULT_RETENTION_POLICY.rules if r.mode is RetentionMode.RETAIN_INDEFINITE}
        self.assertNotEqual(indefinite, set(RetentionClass))

    def test_variant_kind_persisted_default_matches_schema(self) -> None:
        from pathlib import Path
        sql = (Path(__file__).resolve().parents[1] / "migrations" / "001_initial.sql").read_text(encoding="utf-8")
        self.assertIn("variant_kind TEXT NOT NULL DEFAULT 'RETAIN_INDEFINITE'", sql)
        self.assertNotIn("DEFAULT 'permanent'", sql)


if __name__ == "__main__":
    unittest.main()
