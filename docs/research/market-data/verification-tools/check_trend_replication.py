"""IVV 月度趋势与持有对照。历史 NAV 诊断，不模拟可成交报价。"""

import argparse
from datetime import date
from hashlib import sha256
import json
from math import isclose, isfinite, prod
from pathlib import Path
import unittest

from check_ivv_diagnostics import distribution_events, factor_observations
from check_public_pilot import fund_tables
from check_stress_detection import END, FIRST_YEAR, START, read_index


def load_inputs(workbook, index_csv, factors_zip):
    raw, calendar = workbook.read_bytes(), index_csv.read_bytes()
    identity, rows = fund_tables(raw)
    nav = dict(rows)
    index, _ = read_index(calendar)
    factors, factor_hash = factor_observations(factors_zip)
    dates = list(index)
    if (len(dates) != 2011 or dates[0] != date(2018, 1, 2) or dates[-1] != END
            or set(index) != {d for d in factors if START <= d <= END}
            or not set(index) <= nav.keys()):
        raise ValueError("2018–2025 股票会话、现金利率或基金净值不完整")
    distributions = distribution_events(raw, set(dates))
    # 现金利率只用于事后结算，不进入月末信号。
    cash = [1 + float(factors[d][3]) for d in dates]
    equity = [1.0] + [(nav[d] + float(distributions.get(d, 0))) / nav[prev]
                      for prev, d in zip(dates, dates[1:])]
    if not all(isfinite(x) and x > 0 for x in equity + cash):
        raise ValueError("无效的基金或现金增长倍数")
    # 固定已取样的片段，便于核对上游更新后的文件是否仍有相同输入。
    aligned = "".join(f"{d},{nav[d]:.6f},{distributions.get(d, 0):.6f},{factors[d][3]:.8f}\n"
                      for d in dates)
    sources = {"holdings_as_of": identity["as_of"], "workbook_sha256": sha256(raw).hexdigest(),
               "sp500_sha256": sha256(calendar).hexdigest(), "factor_csv_sha256": factor_hash,
               "aligned_sha256": sha256(aligned.encode()).hexdigest()}
    return dates, equity, cash, sources


def monthly_targets(dates, equity, first, months, lag):
    """以日历找月末。在月末之后第 lag 个会话的净值处切换。"""
    if lag < 1 or months < 1:
        raise ValueError("信号需用完整历史，最早下一会话才可切换")
    ends = [i for i, (d, nxt) in enumerate(zip(dates, dates[1:])) if d.month != nxt.month]
    targets = {}
    for k, end in enumerate(ends):
        if end < first - 1 or end + lag >= len(dates):
            continue
        if k < months:
            raise ValueError("缺少完整的月末回看窗")
        start = ends[k - months]
        targets[end + lag] = prod(equity[start + 1:end + 1]) > 1
    return targets


def replay(dates, equity, cash, first, targets, cost_bp):
    """先结算旧仓，再按该日净值换仓。末日按预定清算口径收取卖出费用。"""
    fee = cost_bp / 10_000
    wealth = peak = 1.0
    drawdown = 0.0
    invested = False
    held_days = 0
    trades = []
    for i in range(first, len(dates)):
        held_days += int(invested)
        wealth *= equity[i] if invested else cash[i]
        target = False if i == len(dates) - 1 else targets.get(i, invested)
        if invested != target:
            wealth = wealth / (1 + fee) if target else wealth * (1 - fee)
            trades.append((dates[i].isoformat(), "buy" if target else "sell"))
            invested = target
        peak = max(peak, wealth)
        drawdown = min(drawdown, wealth / peak - 1)
    return {"return_pct": 100 * (wealth - 1), "max_drawdown_pct": 100 * drawdown,
            "held_days": held_days, "trades": trades}


def explain_delay(dates, equity, cash, first, regular, delayed):
    """核对两条等次数、同费率的路径，只用持有资产不同的日期解释期末财富比。"""
    def positions(trades):
        changes = {day: side for day, side in trades}
        invested = False
        for day in dates[first:]:
            yield invested
            if day.isoformat() in changes:
                invested = changes[day.isoformat()] == "buy"

    if [s for _, s in regular["trades"]] != [s for _, s in delayed["trades"]]:
        raise ValueError("两条路径买卖不匹配，不能约去成本")
    differences = {}
    paired = zip(positions(regular["trades"]), positions(delayed["trades"]))
    for i, (main, late) in enumerate(paired, first):
        if main != late:
            relative = equity[i] / cash[i] if late else cash[i] / equity[i]
            differences[dates[i].isoformat()] = (relative - 1) * 100
    ratio = (100 + delayed["return_pct"]) / (100 + regular["return_pct"])
    if not isclose(prod(1 + x / 100 for x in differences.values()), ratio, rel_tol=1e-12):
        raise ValueError("分歧日无法解释延迟前后的财富差")
    return differences


def diagnostic(workbook, index_csv, factors_zip):
    dates, equity, cash, sources = load_inputs(workbook, index_csv, factors_zip)
    first = next(i for i, d in enumerate(dates) if d.year == FIRST_YEAR)
    results = {}
    monthly_decisions = len({(day.year, day.month) for day in dates[first:]})
    # 固定主参数。其余只作反证，禁止按结果挑选替代版本。
    main, late = (12, 1, 10), (12, 2, 10)
    scenarios = [main, (12, 1, 0), (12, 1, 20), late]
    scenarios.extend((n, 1, 10) for n in (10, 11, 13, 14))
    for months, lag, cost in scenarios:
        targets = monthly_targets(dates, equity, first, months, lag)
        if len(targets) != monthly_decisions:
            raise ValueError(f"应有 {monthly_decisions} 次月度判断")
        candidate = replay(dates, equity, cash, first, targets, cost)
        hold = replay(dates, equity, cash, first, {first: True}, cost)
        results[months, lag, cost] = {
            "lookback_months": months, "lag_sessions": lag, "cost_bp_per_side": cost,
            "trend": candidate, "hold": hold, "difference_pp": candidate["return_pct"] - hold["return_pct"],
        }
    delay = explain_delay(dates, equity, cash, first, results[main]["trend"], results[late]["trend"])
    paths = {tuple(v["trend"]["trades"]) for (_, lag, cost), v in results.items() if (lag, cost) == (1, 10)}
    return {"sources": sources, "sessions": len(dates) - first, "monthly_decisions": monthly_decisions,
            "start": str(dates[first]), "end": str(dates[-1]), "scenarios": list(results.values()),
            "distinct_paths_across_lookbacks": len(paths), "delayed_vs_main_relative_growth_pct": delay}


class TrendChecks(unittest.TestCase):
    def test_signal_uses_only_month_end_and_excludes_same_close(self):
        dates = [date(2024, 1, 31), date(2024, 2, 1), date(2024, 2, 29),
                 date(2024, 3, 1), date(2024, 3, 4)]
        for after in (0.1, 2):
            equity = [1, 0.9, 1.2, after, 1]
            self.assertEqual(monthly_targets(dates, equity, 3, 1, 1), {3: True})
            self.assertEqual(monthly_targets(dates, equity, 3, 1, 2), {4: True})
            with self.assertRaises(ValueError):
                monthly_targets(dates, equity, 3, 1, 0)

    def test_switch_after_return_charge_only_on_changes(self):
        dates = [date(2024, 3, i) for i in (4, 5, 6, 7)]
        result = replay(dates, [2, 1.1, 0.9, 2], [1.01] * 4, 0, {0: True, 1: True, 2: False}, 10)
        self.assertEqual(result["held_days"], 2)
        self.assertEqual(result["trades"], [("2024-03-04", "buy"), ("2024-03-06", "sell")])
        expected = 1.01 ** 2 * 1.1 * 0.9 * 0.999 / 1.001
        self.assertAlmostEqual(result["return_pct"], (expected - 1) * 100)

    def test_delay_compares_previous_positions_and_rejects_wrong_totals(self):
        dates = [date(2024, 3, i) for i in (4, 5, 6)]
        inputs = (dates, [1, 1.25, 1.1], [1, 1, 1], 0)
        main = replay(*inputs, {0: True}, 10)
        late = replay(*inputs, {1: True}, 10)
        diff = explain_delay(*inputs, main, late)
        self.assertEqual(list(diff), ["2024-03-05"])
        self.assertAlmostEqual(diff["2024-03-05"], -20)
        late["return_pct"] += 0.1
        with self.assertRaises(ValueError):
            explain_delay(*inputs, main, late)

    def test_equal_returns_do_not_hide_different_holdings(self):
        dates = [date(2024, 3, i) for i in (4, 5, 6)]
        inputs = (dates, [1, 1, 1], [1, 1, 1], 0)
        main = replay(*inputs, {0: True}, 10)
        late = replay(*inputs, {1: True}, 10)
        self.assertEqual(explain_delay(*inputs, main, late), {"2024-03-05": 0.0})

    def test_last_mark_includes_exit_and_drawdown_from_initial_wealth(self):
        dates = [date(2024, 3, i) for i in (4, 5)]
        result = replay(dates, [1, 1], [1, 1], 0, {0: True}, 20)
        expected = (0.998 / 1.002 - 1) * 100
        self.assertAlmostEqual(result["return_pct"], expected)
        self.assertAlmostEqual(result["max_drawdown_pct"], expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workbook", "sp500_csv", "factors_zip"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(diagnostic(args.workbook, args.sp500_csv, args.factors_zip), indent=2))
