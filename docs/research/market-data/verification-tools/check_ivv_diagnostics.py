"""Public IVV baseline checks. A price/NAV diagnostic and an after-the-fact factor control."""

import argparse
import csv
from datetime import date, datetime
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from check_public_pilot import diagnose_nav, fund_tables, read_fund_workbook, table_records
from check_stress_detection import read_index


def distribution_events(workbook, interval):
    sheets, _ = read_fund_workbook(workbook, {"Historical", "Distributions"})
    historical = {}
    for row in table_records(sheets["Historical"], {"As Of", "Ex-Dividends"}):
        day = datetime.strptime(row["As Of"], "%b %d, %Y").date()
        if day in interval and row["Ex-Dividends"] not in ("", "--", "0"):
            historical[day] = Decimal(row["Ex-Dividends"])
    ledger = {}
    for row in table_records(sheets["Distributions"], {"Ex-Date", "Total Distribution"}):
        day = datetime.strptime(row["Ex-Date"], "%b %d, %Y").date()
        if day in interval:
            ledger[day] = ledger.get(day, Decimal(0)) + Decimal(row["Total Distribution"])
    if historical != ledger:
        raise ValueError("Issuer distribution amount mismatch between workbook sheets")
    return historical


def factor_observations(zip_path):
    with ZipFile(zip_path) as bundle:
        raw = bundle.read("F-F_Research_Data_Factors_daily.csv")
    rows = {}
    for row in csv.reader(io.StringIO(raw.decode("latin-1"))):
        if row and re.fullmatch(r"\d{8}", row[0].strip()):
            day = datetime.strptime(row[0].strip(), "%Y%m%d").date()
            values = tuple(Decimal(x) / 100 for x in row[1:])
            if day in rows or len(values) != 4 or any(abs(x) >= 1 for x in values):
                raise ValueError(f"Invalid daily factors on {day}")
            rows[day] = values
    return rows, hashlib.sha256(raw).hexdigest()


def excess_control(navs, dividends, factors):
    import numpy as np

    records = []
    for (_, prior), (day, nav) in zip(navs, navs[1:]):
        if not 2021 <= day.year <= 2025:
            continue
        market, size, value, cash = map(float, factors[day])
        ivv = (nav + float(dividends.get(day, 0))) / prior - 1
        records.append((day, ivv - cash, market, size, value))
    developed = np.array([row[1:] for row in records if row[0].year <= 2023])
    checked = np.array([row[1:] for row in records if row[0].year >= 2024])
    rng = np.random.default_rng(20261211)
    count, block = len(checked), 20
    starts = rng.integers(0, count - block + 1, size=(10_000, (count + block - 1) // block))
    indices = (starts[:, :, None] + np.arange(block)).reshape(len(starts), -1)[:, :count]
    output = {"development_days": len(developed), "evaluation_days": count, "models": {}}
    for name, k in (("market", 1), ("ff3", 3)):
        x = np.column_stack((np.ones(len(developed)), developed[:, 1:1 + k]))
        weights, _, rank, _ = np.linalg.lstsq(x, developed[:, 0], rcond=None)
        if rank != k + 1:
            raise ValueError(f"Rank deficient factor model: {name}")
        after_exposures = checked[:, 0] - checked[:, 1:1 + k] @ weights[1:]
        bootstrap = np.mean(after_exposures[indices], axis=1)
        output["models"][name] = {
            "development_beta": [round(float(x), 5) for x in weights[1:]],
            "evaluation_gross_excess_daily_bp": round(np.mean(checked[:, 0]) * 10_000, 4),
            "evaluation_after_exposures_daily_bp": round(np.mean(after_exposures) * 10_000, 4),
            "evaluation_95pct_block_interval_daily_bp": [
                round(v * 10_000, 4) for v in np.quantile(bootstrap, [0.025, 0.975])
            ],
        }
    return output


def diagnose(workbook_path, sp500_path, factors_path):
    raw = workbook_path.read_bytes()
    identity, navs = fund_tables(raw)
    index, blanks = read_index(sp500_path.read_bytes())
    nav_dates = {day for day, _ in navs}
    if not set(index) <= nav_dates:
        raise ValueError("Missing IVV NAV on a date with both index and equity observations")
    aligned = [(day, nav) for day, nav in navs if day in index]
    dividends = distribution_events(raw, set(index))
    factors, factor_hash = factor_observations(factors_path)
    nav_only = [(day, day in blanks) for day, _ in navs if min(index) <= day <= max(index) and day not in index]
    return {
        "workbook_sha256": hashlib.sha256(raw).hexdigest(), "workbook": identity,
        "factor_csv_sha256": factor_hash,
        "nav_only_dates_and_index_blank": [(str(day), blank) for day, blank in nav_only],
        "issuer_distribution_events_2021_2025": sum(day.year >= 2021 for day in dividends),
        "original_short_window": diagnose_nav(navs, date(2026, 9, 1), date(2026, 11, 30)),
        "equity_date_crps": diagnose_nav(aligned, date(2021, 1, 1), date(2025, 12, 31)),
        "ivv_exposure_control": excess_control(aligned, dividends, factors),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workbook", "sp500_csv", "factors_zip"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(diagnose(args.workbook, args.sp500_csv, args.factors_zip), indent=2, ensure_ascii=False))
