"""Evaluate dated VIX alerts against subsequent S&P 500 price losses."""

import argparse
import csv
import hashlib
import io
import json
from collections import deque
from datetime import date
from decimal import Decimal
from math import ceil
from pathlib import Path
import unittest

from check_risk_contracts import read_closes, volatility_states


START = date(2018, 1, 1)
END = date(2025, 12, 31)
FIRST_YEAR = 2021


def read_index(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not {"observation_date", "SP500"}.issubset(reader.fieldnames or ()):
        raise ValueError("Missing FRED headers")
    closes, blank_days = {}, set()
    prior = None
    for row in reader:
        day = date.fromisoformat(row["observation_date"])
        if not START <= day <= END:
            continue
        if prior is not None and day <= prior:
            raise ValueError(f"Unordered or duplicate index date {day}")
        prior = day
        if row["SP500"] in ("", "."):
            blank_days.add(day)
            continue
        price = Decimal(row["SP500"])
        if not price.is_finite() or price <= 0:
            raise ValueError(f"Invalid index close on {day}")
        closes[day] = price
    return closes, blank_days


def advisory_flags(rows):
    history = deque(maxlen=252)
    for _, close in rows:
        # This advisory is evaluated on the same subsequent opportunity as the old rule.
        prior_p90 = sorted(history)[ceil(.9 * 252) - 1] if len(history) == 252 else None
        yield prior_p90 is not None and close >= 25 and close > prior_p90
        history.append(close)


def score(positions, flags, losses):
    pairs = [(flags[i - 1], losses[i]) for i in positions]
    return {
        "opportunities": len(pairs),
        "flagged": sum(flag for flag, _ in pairs),
        "losses": sum(loss for _, loss in pairs),
        "captured": sum(flag and loss for flag, loss in pairs),
        "missed": sum(not flag and loss for flag, loss in pairs),
        "flagged_without_target_loss": sum(flag and not loss for flag, loss in pairs),
    }


def diagnostic(vix_path, index_path):
    """Use the previous observed close for each scored close-to-close return."""
    raw_vix, raw_index = vix_path.read_bytes(), index_path.read_bytes()
    rows = read_closes(io.StringIO(raw_vix.decode("utf-8-sig")), START, END)
    index, blank_days = read_index(raw_index)
    vix_only = {day for day, _ in rows if day not in index}
    if not vix_only <= blank_days:
        raise ValueError("Unexpected VIX-only dates without an explicit FRED row")
    equity_rows = [(day, close) for day, close in rows if day in index]
    if [day for day, _ in equity_rows] != list(index):
        raise ValueError("VIX and S&P 500 observation dates differ")
    rows = equity_rows
    states = list(volatility_states(rows))
    baseline = [state.episode_start is not None for state in states]
    advisory = list(advisory_flags(rows))
    prices = list(index.values())
    outcomes = [None] + [b / a - 1 for a, b in zip(prices, prices[1:])]
    losses = [v is not None and v <= Decimal("-.02") for v in outcomes]
    output = {"source_vix_sha256": hashlib.sha256(raw_vix).hexdigest(),
              "source_sp500_sha256": hashlib.sha256(raw_index).hexdigest(),
              "observations": len(rows), "vix_closes_on_blank_index_dates": len(vix_only),
              "aligned_sha256": hashlib.sha256(
                  "".join(f"{day},{vix.normalize():f},{index[day].normalize():f}\n"
                          for day, vix in rows).encode()
              ).hexdigest(), "windows": {}}
    choices = [(str(year), [i for i, (day, _) in enumerate(rows) if day.year == year])
               for year in range(FIRST_YEAR, END.year + 1)]
    all_positions = [i for _, positions in choices for i in positions]
    if not all_positions or any(not p for _, p in choices):
        raise ValueError("Missing evaluation year")
    choices.append(("2021–2025", all_positions))
    for name, positions in choices:
        output["windows"][name] = {
            "rolling_max_episode": score(positions, baseline, losses),
            "elevated_volatility_advisory": score(positions, advisory, losses),
            "either": score(positions, [a or b for a, b in zip(baseline, advisory)], losses),
        }
    output["largest_misses_by_both"] = [
        {"loss_date": str(rows[i][0]), "loss_percent": round(float(outcomes[i] * 100), 3),
         "prior_vix": float(rows[i - 1][1])}
        for i in sorted(all_positions, key=outcomes.__getitem__)
        if losses[i] and not baseline[i - 1] and not advisory[i - 1]
    ][:5]
    return output


class TimingTests(unittest.TestCase):
    def test_a_flag_on_the_loss_close_cannot_cover_that_loss(self):
        summary = score([1, 2], [False, True, False], [False, True, False])
        self.assertEqual((summary["missed"], summary["captured"]), (1, 0))
        self.assertEqual(summary["flagged_without_target_loss"], 1)

    def test_advisory_requires_prewarm_and_uses_only_prior_closes(self):
        rows = [(None, 20)] * 252 + [(None, 26), (None, 30)]
        flags = list(advisory_flags(rows))
        self.assertEqual(flags[-3:], [False, True, True])
        self.assertEqual(list(advisory_flags(rows[:-1])), flags[:-1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vix_csv", type=Path)
    parser.add_argument("sp500_csv", type=Path)
    args = parser.parse_args()
    print(json.dumps(diagnostic(args.vix_csv, args.sp500_csv), indent=2, ensure_ascii=False))
