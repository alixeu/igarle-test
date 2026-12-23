"""Offline reference examples for the design contracts. No broker connection."""

import argparse
import csv
import hashlib
import io
import json
import sqlite3
import unittest
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional


def read_closes(stream, start, end):
    reader = csv.DictReader(stream)
    if not {"DATE", "CLOSE"}.issubset(reader.fieldnames or ()):
        raise ValueError("Missing Cboe headers")
    rows = []
    for row in reader:
        day = datetime.strptime(row["DATE"], "%m/%d/%Y").date()
        if start <= day <= end:
            close = Decimal(row["CLOSE"])
            if not close.is_finite() or close <= 0 or (rows and day <= rows[-1][0]):
                raise ValueError("Invalid close or out-of-order date")
            rows.append((day, close))
    return rows


@dataclass(frozen=True)
class VolatilityObservation:
    day: date
    close: Optional[Decimal]
    prior_max: Optional[Decimal]
    above_prior_high: bool
    episode_start: Optional[date]
    recovery_line: Optional[Decimal]


def volatility_states(rows, lookback=252):
    window = deque(maxlen=lookback)
    started = None
    recovery_line = None
    calm_closes = 0
    for day, close in rows:
        prior_max = max(window) if len(window) == lookback else None
        if close is None:  # an expected session with no verified close
            calm_closes = 0
            yield VolatilityObservation(day, None, prior_max, False, started, recovery_line)
            continue
        crossed = prior_max is not None and close > prior_max
        if started is None and crossed:
            started = day
            recovery_line = sorted(window)[ceil(0.90 * lookback) - 1]
        if started is not None:
            calm_closes = calm_closes + 1 if close <= recovery_line else 0
            if calm_closes == 2:
                started, recovery_line, calm_closes = None, None, 0
        yield VolatilityObservation(day, close, prior_max, crossed, started, recovery_line)
        window.append(close)


def public_sample(path):
    raw = path.read_bytes()
    rows = read_closes(io.StringIO(raw.decode("utf-8-sig")), date(2018, 1, 1), date(2020, 3, 31))
    canonical = "".join(f"{day},{close.normalize():f}\n" for day, close in rows)
    result = {"file_sha256": hashlib.sha256(raw).hexdigest(),
              "slice_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
              "slice_rows": len(rows), "windows": {}}
    states = list(volatility_states(rows))
    for month in ("2019-04", "2020-03"):
        matches = [s for s in states if s.day.isoformat().startswith(month)]
        if not matches or any(s.prior_max is None for s in matches):
            raise ValueError(f"Insufficient history for {month}")
        alerts = [{"close_date": str(s.day), "close": float(s.close), "prior_max": float(s.prior_max)}
                  for s in matches if s.above_prior_high]
        episodes = {str(s.episode_start): float(s.recovery_line) for s in matches if s.episode_start}
        result["windows"][month] = {"observations": len(matches), "alerts": alerts,
                                    "restricted_closes": sum(s.episode_start is not None for s in matches),
                                    "episodes_and_recovery_lines": episodes}
    return result


def risk_room(authorized, tier_limit, previously_allowed, occupied, loss_episode):
    bounds = [authorized, tier_limit]
    if loss_episode:
        bounds.append(previously_allowed)
    return max(0, min(bounds) - occupied)


def releasable_shares(ordered, terminal_total, executions, account_matches):
    if not account_matches or type(ordered) is not int or type(terminal_total) is not int:
        return 0
    if not 0 <= terminal_total <= ordered:
        return 0
    by_id = {}
    for execution_id, qty in executions:
        if not execution_id or type(qty) is not int or qty <= 0:
            return 0
        if execution_id in by_id and by_id[execution_id] != qty:
            return 0
        by_id[execution_id] = qty
    if sum(by_id.values()) != terminal_total:
        return 0
    return ordered - terminal_total


def reserve(database, intent, amount):
    """Exercise single-account admission with two independent SQLite writers."""
    if amount <= 0:
        raise ValueError("Reserve amount must be positive")
    connection = sqlite3.connect(database, timeout=5)
    try:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT amount FROM intent WHERE id=?", (intent,)).fetchone()
            if existing:
                if existing[0] != amount:
                    raise ValueError("Existing intent has a different amount")
                return False
            updated = connection.execute(
                "UPDATE account SET available=available-? WHERE available>=?", (amount, amount))
            if updated.rowcount != 1:
                return False
            connection.execute("INSERT INTO intent VALUES (?, ?, 'reserved')", (intent, amount))
            return True
    finally:
        connection.close()


def claim_first_send(database, intent):
    connection = sqlite3.connect(database)
    try:
        with connection:
            updated = connection.execute(
                "UPDATE intent SET state='possibly_sent' WHERE id=? AND state='reserved'", (intent,))
            return updated.rowcount == 1
    finally:
        connection.close()


def checkpoint(events):
    head = bytes(32)
    for seq, event in enumerate(events, 1):
        data = json.dumps(["paper-account", seq, event], sort_keys=True, separators=(",", ":"))
        head = hashlib.sha256(head + data.encode()).digest()
    return len(events), head.hex()


class RiskContracts(unittest.TestCase):
    def test_only_prior_observations_and_strict_exceedance(self):
        dates = [date(2020, 1, 1) + timedelta(days=i) for i in range(6)]
        before = list(volatility_states(zip(dates, [8, 10, 9, 10, 12, 50]), 3))
        after = list(volatility_states(zip(dates, [8, 10, 9, 10, 12, 500]), 3))
        self.assertEqual([s.prior_max for s in before], [None, None, None, 10, 10, 12])
        self.assertEqual([s.day for s in before if s.above_prior_high], dates[4:])
        self.assertEqual(before[:5], after[:5])

    def test_recovery_line_is_frozen_until_two_calm_closes(self):
        levels = [12, 15, 16, 42, 82, 75, 76, 15, 71, 16, 15]
        days = [date(2020, 1, 1) + timedelta(days=i) for i in range(len(levels))]
        states = list(volatility_states(zip(days, levels), 3))
        self.assertEqual([s.recovery_line for s in states[3:-1]], [16] * 7)
        self.assertEqual(states[6].episode_start, days[3])
        self.assertIsNone(states[-1].episode_start)

    def test_missing_scheduled_close_breaks_recovery_streak(self):
        levels = [10, 11, 20, 10, None, 10, 10]
        days = [date(2020, 1, 1) + timedelta(days=i) for i in range(len(levels))]
        states = list(volatility_states(zip(days, levels), 2))
        self.assertEqual(states[-2].episode_start, days[2])
        self.assertIsNone(states[-1].episode_start)

    def test_duplicate_or_invalid_market_observation(self):
        for lines in ("01/03/2020,10\n01/03/2020,12", "01/03/2020,NaN", "01/03/2020,0"):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                read_closes(io.StringIO("DATE,CLOSE\n" + lines), date(2020, 1, 1), date(2020, 1, 31))

    def test_loss_episode_cannot_raise_the_prior_cap(self):
        self.assertEqual(risk_room(300, 200, 100, 40, True), 60)
        self.assertEqual(risk_room(600, 200, 100, 40, True), 60)
        self.assertEqual(risk_room(600, 50, 100, 55, True), 0)
        self.assertEqual(risk_room(300, 200, 100, 40, False), 160)

    def test_tail_path_and_unexecuted_exit(self):
        wealth = Decimal("100")
        path = []
        for move in (Decimal(".50"), Decimal("-.40")):
            wealth *= 1 + move
            path.append(wealth)
        self.assertEqual(path, [150, 90])
        self.assertEqual(1 - path[-1] / max(path), Decimal(".40"))
        shares, filled = 10, 0
        settled = (shares - filled) * 60 + filled * 95
        self.assertEqual(settled, 600)  # liquidation blocked after the price crossed 95

    def test_terminal_fill_cash_and_duplicates(self):
        first = [("a", 4)]
        complete = first + [("a", 4), ("b", 2)]
        self.assertEqual(releasable_shares(10, None, first, True), 0)
        self.assertEqual(releasable_shares(10, 6, first, True), 0)
        self.assertEqual(releasable_shares(10, 6, complete, False), 0)
        self.assertEqual(releasable_shares(10, 6, complete, True), 4)
        self.assertEqual(releasable_shares(10, 6, complete + [("b", 3)], True), 0)
        self.assertEqual(releasable_shares(10, 6, [("a", 8), ("b", -2)], True), 0)
        self.assertEqual(releasable_shares(10, 6, [("", 6)], True), 0)

    def test_competing_intents_and_unknown_after_restart(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "account.sqlite"
            setup = sqlite3.connect(db)
            setup.executescript("CREATE TABLE account(available INTEGER); INSERT INTO account VALUES (100);"
                                "CREATE TABLE intent(id TEXT PRIMARY KEY, amount INTEGER, state TEXT);")
            setup.close()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda key: reserve(db, key, 80), ("a", "b")))
            self.assertEqual(sum(results), 1)
            winner = ("a", "b")[results.index(True)]
            self.assertFalse(reserve(db, winner, 80))
            with self.assertRaises(ValueError):
                reserve(db, winner, 70)
            self.assertTrue(claim_first_send(db, winner))
            self.assertFalse(claim_first_send(db, winner))  # fresh connection after a lost response
            verify = sqlite3.connect(db)
            try:
                self.assertEqual(verify.execute("SELECT available FROM account").fetchone(), (20,))
                self.assertEqual(verify.execute("SELECT state FROM intent").fetchall(), [("possibly_sent",)])
            finally:
                verify.close()

    def test_sealed_prefix_detects_changed_or_truncated_events(self):
        events = [{"decision": "hold"}, {"deposit": 100}, {"fee": 2}]
        trusted_anchor = checkpoint(events)
        self.assertNotEqual(checkpoint(events[:-1]), trusted_anchor)
        self.assertNotEqual(checkpoint([events[1], events[0], events[2]]), trusted_anchor)
        self.assertNotEqual(checkpoint([*events[:2], {"fee": 1}]), trusted_anchor)
        self.assertEqual(checkpoint((events + [{"correction": 1}])[:3]), trusted_anchor)

    def test_beta_only_and_incremental_cost(self):
        factor = [-2, -1, 1, 2]  # excess return, in percentage points
        cost = Decimal(".1")
        net = [Decimal(x) * 2 - cost for x in factor]
        factor_mean, net_mean = sum(factor) / len(factor), sum(net) / len(net)
        self.assertEqual(factor_mean, 0)
        beta = sum(x * (y - net_mean) for x, y in zip(factor, net)) / sum(x * x for x in factor)
        self.assertEqual(beta, 2)
        self.assertEqual(net_mean - beta * Decimal(factor_mean), -cost)

    def test_missed_fill_is_charged_only_in_relative_attribution(self):
        starting_cash, target_shares, decision_price = 100, 5, 20
        final_mark, research_fee = 22, 2
        reference = starting_cash + target_shares * (final_mark - decision_price)
        for filled, fill_price, expected_wealth in [(0, 20, 98), (2, 21, 100), (5, 20, 108)]:
            with self.subTest(filled=filled, fill_price=fill_price):
                broker_cash = starting_cash - filled * fill_price
                economic_wealth = broker_cash + filled * final_mark - research_fee
                missed = (target_shares - filled) * (final_mark - decision_price)
                execution_cost = filled * (fill_price - decision_price)
                self.assertEqual(economic_wealth, expected_wealth)
                self.assertEqual(reference - economic_wealth, missed + execution_cost + research_fee)

    def test_price_loss_bound_includes_unknown_buys_when_exits_cannot_fill(self):
        cash, existing_value = 1000, 600
        maximum_buy, known_fee = 3 * 80, 2
        initial_wealth = cash + existing_value
        price_loss_bound = existing_value + maximum_buy
        for shares_filled in range(4):
            with self.subTest(shares_filled=shares_filled):
                ending_cash = cash - shares_filled * 80 - known_fee
                final_wealth = ending_cash  # all stocks went to zero, the sale never filled
                loss = initial_wealth - final_wealth
                self.assertLessEqual(loss, price_loss_bound + known_fee)
                if shares_filled == 3:
                    self.assertEqual(loss, 842)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vix-csv", type=Path)
    args, remaining = parser.parse_known_args()
    if args.vix_csv:
        print(json.dumps(public_sample(args.vix_csv), indent=2))
    else:
        unittest.main(argv=[__file__, *remaining], verbosity=2)
