"""Run deterministic fault scenarios and physical local process-crash tests."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime, time, timedelta
import argparse
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import unittest
from zoneinfo import ZoneInfo

from operations_drill import (
    Admission, Fill, GateClosed, Health, Ledger, Order, SimBroker,
    operations_allow, replay_account, verify_prefix,
)


ADMISSION = Admission(now=100, clock_error=0, quote_at=99, quote_received=100,
                      deadline=106, authorization_end=200)


def setup(folder):
    broker = SimBroker(folder / "broker.db")
    ledger = Ledger(folder / "ledger.db")
    if not ledger.audit():
        assert ledger.reconcile(broker.snapshot())
    return ledger, broker


def simulate_crash(folder, point):
    return subprocess.run([sys.executable, "-B", __file__, "--crash", str(folder), point],
                          capture_output=True, check=False, timeout=10)


def summarize_ns(samples):
    ranked = sorted(samples)
    return {"n": len(ranked), **{f"p{p}_ms": round(ranked[(p * len(ranked) + 99) // 100 - 1] / 1e6, 3)
                                for p in (50, 95, 99)}}


def timings(folder, count):
    ledger, broker = setup(folder)
    readings = []
    for i in range(count):
        order = Order(f"timed-{i}", "buy", 1, 100)
        started = perf_counter_ns()
        assert ledger.reserve(order)
        assert ledger.send_once(order.key, broker, 1, lambda: ADMISSION)
        readings.append(perf_counter_ns() - started)
        broker.change(order.key, "canceled")
        assert ledger.reconcile(broker.snapshot())
    return summarize_ns(readings)


def simulated_sessions():
    # Fixed drill inputs. Virtual time does not wait for a calendar month.
    begin, end = date(2025, 11, 20), date(2025, 12, 25)
    closed = {date(2025, 11, 27), end}
    early = {date(2025, 11, 28), date(2025, 12, 24)}
    eastern = ZoneInfo("America/New_York")
    for offset in range((end - begin).days + 1):
        day = begin + timedelta(days=offset)
        at = int(datetime.combine(day, time(9, 35), eastern).timestamp())
        yield day, at, day.weekday() < 5 and day not in closed, day in early


def operating_window(folder, unresolved):
    ledger, broker = setup(folder)
    rows = list(simulated_sessions())
    last_day = rows[-1][1]
    stale_quote_day = date(2025, 11, 28)
    research_fault_day = date(2025, 12, 3)
    expiring_authority = last_day - 86400
    stock_started = rows[0][1]
    since = None
    reasons, days_without_new_risk = Counter(), 0
    recoveries, attempted_orders = 0, []
    first_human_deadline = None
    saw_cash_conflict = False
    for i, (day, now, opened, early) in enumerate(rows):
        ledger = Ledger(ledger.path)  # reopen durable state after each virtual day
        closing = int(datetime.combine(day, time(13 if early else 16), ZoneInfo("America/New_York")).timestamp())
        normal = Admission(now, 0, now-1, now, min(now+300, closing-300), last_day+1, opened)
        if i == 0:
            assert ledger.reserve(Order("entry", "buy", 10, 100, 1))
            assert ledger.send_once("entry", broker, 1, lambda: normal)
            broker.change("entry", "open", [Fill("first", "entry", 4, 99, 4)])
            assert not ledger.reconcile(broker.snapshot())
            since = stock_started
        if i == 1 and not unresolved:
            broker.change("entry", "canceled", [Fill("late", "entry", 2, 100, 2)])
            partial = broker.snapshot()
            # Missing execution and a contradictory cash report cannot release any remainder.
            partial = replace(partial, fills=partial.fills[:1], cash=partial.cash+1)
            saw_cash_conflict = not ledger.reconcile(partial) and ledger.report()["cash_held"] == 606
            assert saw_cash_conflict
            assert ledger.reconcile(broker.snapshot())
            recoveries += 1
            since = None
        report = ledger.report()
        state = Health(now, last_day, now, expiring_authority if unresolved else last_day+1,
                       report["shares"], since, opened, quote_good=day != stale_quote_day,
                       research_semantics_good=day != research_fault_day)
        issues = state.restrictions(30, 24 * 3600)
        reasons.update(issues)
        days_without_new_risk += bool(issues)
        if first_human_deadline is None and (
                "unknown_requires_owner" in issues or "authorization_gap" in issues):
            first_human_deadline = str(day)
        if day == stale_quote_day:
            allowed = replace(normal, quote_at=now-6)
            assert allowed.rejection() == "quote"
            assert not operations_allow(issues, independent_exit=True)
        if day == research_fault_day and not unresolved:
            # Research is isolated. A separate, already authorized exit can still run.
            assert issues == ("research_isolated",)
            assert not operations_allow(issues) and operations_allow(issues, independent_exit=True)
            assert ledger.reserve(Order("exit", "sell", 6, 90, 1))
            assert ledger.send_once("exit", broker, 1, lambda: normal)
            broker.change("exit", "filled", [Fill("exit-fill", "exit", 6, 98, 6)])
            assert ledger.reconcile(broker.snapshot())
        if unresolved:
            assert not ledger.reserve(Order(f"new-{i}", "buy", 1, 100))
    report = ledger.report()
    trace = ledger.audit()
    assert replay_account(trace, trace[-1][::2]) == report
    return {"calendar_days": len(rows), "planned_sessions": sum(row[2] for row in rows),
            "half_days": sum(row[3] for row in rows), "days_with_restriction": days_without_new_risk,
            "automatic_entry_reconciliations": recoveries, "reasons": dict(reasons),
            "first_human_deadline_date": first_human_deadline, "saw_cash_conflict": saw_cash_conflict,
            "simulator_send_calls": broker.traffic(), "replayed_audit_events": len(trace), "ending": report}


class ExecutionFaults(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)
        self.ledger, self.broker = setup(self.path)

    def order(self, key="order"):
        order = Order(key, "buy", 10, 100, 1)
        self.assertTrue(self.ledger.reserve(order))
        return order

    def test_process_dies_before_egress_after_durable_claim(self):
        order = self.order()
        result = simulate_crash(self.path, "before_egress")
        self.assertEqual(result.returncode, 47, result.stderr)
        recovered = Ledger(self.ledger.path)
        self.assertFalse(recovered.send_once(order.key, self.broker, 1, lambda: ADMISSION))
        self.assertFalse(recovered.reconcile(self.broker.snapshot()))
        self.assertEqual((self.broker.traffic(), recovered.report()["cash_held"]), ([], 1010))

    def test_process_dies_after_egress_commit_before_acknowledgment(self):
        order = self.order()
        result = simulate_crash(self.path, "after_egress")
        self.assertEqual(result.returncode, 47, result.stderr)
        recovered = Ledger(self.ledger.path)
        self.assertFalse(recovered.send_once(order.key, self.broker, 1, lambda: ADMISSION))
        self.broker.change(order.key, "filled", [Fill("fill", order.key, 10, 100, 10)])
        self.assertTrue(recovered.reconcile(self.broker.snapshot()))
        report = recovered.report()
        self.assertEqual((self.broker.traffic(), report["shares"], report["cash"]), ([order.key], 10, 98_990))

    def test_shared_budget_and_competing_workers_have_one_send_call(self):
        orders = [Order(k, "buy", 8, 10_000) for k in ("a", "b")]
        with ThreadPoolExecutor(max_workers=2) as workers:
            accepted = list(workers.map(Ledger(self.ledger.path).reserve, orders))
        self.assertEqual(sum(accepted), 1)
        key = orders[accepted.index(True)].key
        with ThreadPoolExecutor(max_workers=2) as workers:
            calls = list(workers.map(lambda _: Ledger(self.ledger.path).send_once(
                key, self.broker, 1, lambda: ADMISSION), range(2)))
        self.assertEqual((sum(calls), self.broker.traffic()), (1, [key]))

    def test_old_sender_loses_fence_between_check_and_egress(self):
        order = self.order()
        with self.assertRaises(GateClosed):
            self.ledger.send_once(order.key, self.broker, 1, lambda: ADMISSION,
                                  lambda _: self.broker.fence(stopped=True))
        self.assertEqual(self.broker.traffic(), [])
        self.assertEqual(self.ledger.report()["states"][order.key], "not_sent")
        self.assertEqual(self.ledger.report()["cash_held"], 0)
        self.assertTrue(self.ledger.report()["blocked"])

    def test_unknown_quote_or_deadline_is_rejected_again_at_egress(self):
        order = self.order()
        reads = iter([ADMISSION, replace(ADMISSION, now=104, clock_error=2)])
        with self.assertRaises(GateClosed):
            self.ledger.send_once(order.key, self.broker, 1, lambda: next(reads))
        self.assertEqual(self.broker.traffic(), [])
        self.assertEqual(self.ledger.report()["states"][order.key], "not_sent")

    def test_equal_deadline_expiry_before_claim_releases_never_sent_intent(self):
        order = self.order()
        self.assertFalse(self.ledger.send_once(order.key, self.broker, 1,
                                               lambda: replace(ADMISSION, deadline=100)))
        self.assertEqual(self.ledger.report()["states"][order.key], "expired")
        self.assertEqual((self.broker.traffic(), self.ledger.report()["cash_held"]), ([], 0))

    def test_delayed_duplicate_and_out_of_order_fills(self):
        order = self.order()
        self.assertTrue(self.ledger.send_once(order.key, self.broker, 1, lambda: ADMISSION))
        first = Fill("f1", order.key, 4, 100, 4)
        second = Fill("f2", order.key, 2, 99, 2)
        self.broker.change(order.key, "open", [first])
        partial = self.broker.snapshot()
        self.assertFalse(self.ledger.reconcile(partial))
        self.assertEqual(self.ledger.report()["shares"], 4)
        self.broker.change(order.key, "canceled", [second])
        final = self.broker.snapshot()
        self.assertFalse(self.ledger.reconcile(replace(final, fills=(first, first))))
        self.assertEqual(self.ledger.report()["cash_held"], 606)
        self.assertFalse(self.ledger.reconcile(partial))
        self.assertFalse(self.ledger.reconcile(replace(final, cash=final.cash + 2)))
        self.assertEqual(self.ledger.report()["cash_held"], 404)
        self.assertTrue(self.ledger.reconcile(replace(final, fills=(second, first, second))))
        report = self.ledger.report()
        self.assertEqual((report["cash"], report["shares"], report["cash_held"]), (99_396, 6, 0))
        self.assertTrue(self.ledger.reconcile(final))
        self.assertEqual(self.ledger.report(), report)
        trace = self.ledger.audit()
        self.assertEqual(replay_account(trace, trace[-1][::2]), report)

    def test_halt_and_sell_reservations_keep_inventory_protected(self):
        order = self.order()
        self.assertTrue(self.ledger.send_once(order.key, self.broker, 1, lambda: ADMISSION))
        self.broker.change(order.key, "filled", [Fill("f", order.key, 10, 100, 10)])
        self.assertTrue(self.ledger.reconcile(self.broker.snapshot()))
        self.assertTrue(self.ledger.reserve(Order("exit", "sell", 8, 90)))
        self.assertFalse(self.ledger.reserve(Order("overlap", "sell", 3, 90)))
        self.assertFalse(self.ledger.send_once("exit", self.broker, 1,
                                               lambda: replace(ADMISSION, open_market=False)))
        self.assertEqual(self.ledger.report()["shares_held"], 8)
        self.assertEqual(self.broker.traffic(), [order.key])

    def test_an_independent_prefix_rejects_older_backup_and_changed_event(self):
        backup = self.path / "old.db"
        copyfile(self.ledger.path, backup)
        self.order()
        events = self.ledger.audit()
        anchor = events[-1][::2]
        self.assertTrue(verify_prefix(events, anchor))
        with self.assertRaises(GateClosed):
            replay_account(Ledger(backup).audit(), anchor)
        seq, body, head = events[-1]
        self.assertFalse(verify_prefix([*events[:-1], (seq, body + " ", head)], anchor))

    def test_stale_heartbeat_even_with_live_market_data_blocks_admission(self):
        state = Health(100, 200, 69, 300, 2)
        issues = state.restrictions(heartbeat_seconds=30, maximum_unknown_seconds=30)
        self.assertEqual(issues, ("heartbeat",))
        self.assertFalse(operations_allow(issues, independent_exit=True))

    def test_expiring_exit_authority_separates_cash_from_existing_exposure(self):
        state = Health(100, 200, 100, 200, 1)
        self.assertEqual(state.restrictions(30, 24 * 3600), ("authorization_gap",))
        self.assertEqual(replace(state, stock_exposure=0).restrictions(30, 24 * 3600), ())
        unknown = replace(state, stock_exposure=0, pending_since=100)
        self.assertEqual(unknown.restrictions(30, 24 * 3600), ("pending", "authorization_gap"))

    def test_long_horizon_with_recovery_and_covers_independent_exit(self):
        outcome = operating_window(self.path, unresolved=False)
        self.assertEqual(outcome["calendar_days"], 36)
        self.assertTrue(outcome["saw_cash_conflict"])
        self.assertEqual(outcome["simulator_send_calls"], ["entry", "exit"])
        self.assertEqual(outcome["automatic_entry_reconciliations"], 1)
        self.assertIsNone(outcome["first_human_deadline_date"])
        self.assertEqual(outcome["ending"]["shares"], 0)

    def test_long_horizon_with_no_external_resolution_remains_blocked(self):
        outcome = operating_window(self.path, unresolved=True)
        self.assertEqual(outcome["calendar_days"], 36)
        self.assertEqual(outcome["simulator_send_calls"], ["entry"])
        self.assertEqual(outcome["ending"]["shares"], 4)
        self.assertEqual(outcome["ending"]["cash_held"], 606)
        self.assertTrue(outcome["ending"]["blocked"])
        self.assertIsNotNone(outcome["first_human_deadline_date"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crash", nargs=2, help=argparse.SUPPRESS)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    if args.crash:
        import os

        folder, point = args.crash
        ledger, broker = setup(Path(folder))

        def fail(hook):
            if hook == point:
                os._exit(47)

        ledger.send_once("order", broker, 1, lambda: ADMISSION, fail)
        raise SystemExit(2)
    if args.report:
        result = {}
        for key, unresolved in [("recovers", False), ("unresolved", True)]:
            with TemporaryDirectory() as folder:
                result[key] = operating_window(Path(folder), unresolved)
        with TemporaryDirectory() as folder:
            result["local_reserve_and_simulator_receipt"] = timings(Path(folder), 150)
        print(json.dumps(result, indent=2))
    else:
        unittest.main(argv=[__file__], verbosity=2)
