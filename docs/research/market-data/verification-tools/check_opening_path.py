"""Offline checks for the single-Agent opening publication and egress rules."""

from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_operations_drill import ADMISSION, setup
from operations_drill import Fill, NeverSent, Order


@dataclass(frozen=True)
class OpeningInputs:
    selection_complete: bool
    selection_received: int
    eligible: bool
    baseline_version: str | None
    note_received: int | None = None
    note_verified: bool = False


@dataclass(frozen=True)
class OpeningResult:
    status: str
    baseline_version: str | None = None
    note_included: bool = False


def opening_result(inputs, readback_upper, *, selection_end=5, ai_end=10, publish_end=15):
    """Time values use minutes relative to the snapshot in these fixtures."""
    if not inputs.selection_complete or not 0 <= inputs.selection_received <= selection_end:
        return OpeningResult("selection_unknown")
    if readback_upper is None or not inputs.selection_received <= readback_upper <= publish_end:
        return OpeningResult("unproven_or_late")
    if not inputs.eligible or inputs.baseline_version is None:
        return OpeningResult("observation")
    note = (inputs.note_verified and inputs.note_received is not None
            and inputs.selection_received <= inputs.note_received <= min(ai_end, readback_upper))
    return OpeningResult("qualified_baseline", inputs.baseline_version, note)


def can_start_model(now_upper, work_upper, release_buffer, deadline):
    return min(work_upper, release_buffer) >= 0 and now_upper + work_upper + release_buffer < deadline


@dataclass(frozen=True)
class EvidenceProgress:
    """Trusted material-event progress scoped to an order's dependencies."""

    recorded: int
    applied: int
    fresh: bool = True
    disqualified: bool = False

    def rejection(self, evaluated_watermark):
        if self.disqualified:
            return "evidence_disqualified"
        if not self.fresh or self.applied != self.recorded or self.applied < evaluated_watermark:
            return "evidence_gap"
        if self.applied > evaluated_watermark:
            return "target_requires_recheck"
        return None


class OpeningPathTests(unittest.TestCase):
    def setUp(self):
        self.good = OpeningInputs(True, 5, True, "quant-v1", 10, True)

    def test_publish_on_deadline_with_verified_note(self):
        self.assertEqual(opening_result(self.good, 15), OpeningResult("qualified_baseline", "quant-v1", True))

    def test_late_or_unverified_note_does_not_change_prediction(self):
        variants = [replace(self.good, note_received=11), replace(self.good, note_verified=False),
                    replace(self.good, note_received=None)]
        for inputs in variants:
            self.assertEqual(opening_result(inputs, 15), OpeningResult("qualified_baseline", "quant-v1"))
        self.assertEqual(opening_result(self.good, 9), OpeningResult("qualified_baseline", "quant-v1"))

    def test_failed_ai_discovery_cannot_acquire_independent_rule_identity(self):
        ai = replace(self.good, selection_received=6)
        rule = replace(self.good, selection_received=3, baseline_version="independent-rule", note_received=None)
        self.assertEqual(opening_result(ai, 15).status, "selection_unknown")
        self.assertEqual(opening_result(rule, 15), OpeningResult("qualified_baseline", "independent-rule"))

    def test_disqualified_security_or_missing_base_stays_observation(self):
        self.assertEqual(opening_result(replace(self.good, eligible=False), 15).status, "observation")
        self.assertEqual(opening_result(replace(self.good, baseline_version=None), 15).status, "observation")

    def test_readback_uncertain_or_after_cutoff_loses_formal_status(self):
        for arrival in (None, 16):
            self.assertEqual(opening_result(self.good, arrival).status, "unproven_or_late")

    def test_do_not_start_model_if_remaining_budget_would_consume_buffer(self):
        self.assertTrue(can_start_model(5, 3, 1, 10))
        self.assertFalse(can_start_model(6, 3, 1, 10))

    def test_missing_stale_or_regressing_event_progress_blocks_affected_order(self):
        self.assertEqual(EvidenceProgress(8, 7).rejection(7), "evidence_gap")
        self.assertEqual(EvidenceProgress(7, 7, fresh=False).rejection(7), "evidence_gap")
        self.assertEqual(EvidenceProgress(6, 6).rejection(7), "evidence_gap")

    def test_new_progress_requires_recheck_and_does_not_clear_disqualification(self):
        progress = EvidenceProgress(8, 8)
        self.assertEqual(progress.rejection(7), "target_requires_recheck")
        self.assertIsNone(progress.rejection(8))
        self.assertEqual(replace(progress, disqualified=True).rejection(8), "evidence_disqualified")

    def test_correction_after_local_claim_prevents_first_send(self):
        with TemporaryDirectory() as folder:
            ledger, broker = setup(Path(folder))
            self.assertTrue(ledger.reserve(Order("buy", "buy", 10, 100)))
            progress = EvidenceProgress(7, 7)

            def revise(_):
                nonlocal progress
                progress = EvidenceProgress(8, 8, disqualified=True)

            def admission():
                return replace(ADMISSION, evidence_rejection=progress.rejection(7))

            with self.assertRaises(NeverSent):
                ledger.send_once("buy", broker, 1, admission, revise)
            self.assertEqual(broker.traffic(), [])
            self.assertEqual(ledger.report()["states"]["buy"], "not_sent")
            self.assertEqual(ledger.report()["cash_held"], 0)

    def test_correction_after_send_preserves_old_order_and_exposure(self):
        with TemporaryDirectory() as folder:
            ledger, broker = setup(Path(folder))
            self.assertTrue(ledger.reserve(Order("buy", "buy", 10, 100)))
            self.assertTrue(ledger.send_once("buy", broker, 1, lambda: ADMISSION))
            broker.change("buy", "open", [Fill("first", "buy", 4, 100, 0)])
            self.assertFalse(ledger.reconcile(broker.snapshot()))
            self.assertEqual(EvidenceProgress(8, 8, disqualified=True).rejection(7), "evidence_disqualified")
            self.assertFalse(ledger.reserve(Order("new", "buy", 1, 100)))
            self.assertEqual(broker.traffic(), ["buy"])
            report = ledger.report()
            self.assertEqual((report["shares"], report["cash_held"]), (4, 600))


if __name__ == "__main__":
    unittest.main(verbosity=2)
