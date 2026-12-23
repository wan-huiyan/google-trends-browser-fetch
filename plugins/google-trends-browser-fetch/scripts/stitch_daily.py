"""Join overlapping daily Google Trends CSVs into one series, with an error figure.

Trends gives daily values only for windows under 90 days, and scales every window
so that its own peak is 100. This puts overlapping windows on one scale.

Usage:
    python stitch_daily.py chunk_*.csv --out daily.csv
    python stitch_daily.py chunk_*.csv --reference-weekly weekly.csv --out daily.csv
    python stitch_daily.py --chunks chunks.json --reference-weekly weekly.csv --out daily.csv

The CSVs can come from any fetcher. Each needs a date column (Day, Date, Week or
Time) and one column per term; Google's header lines and "<1" are handled.

How it works (references/stitching-math.md says why):
  1. Sort the files by their first date.
  2. For each next file, take the median of (series so far / new file) on the days
     both have, per term, and multiply the new file by it.
  3. Average the values on shared days.
  4. With a weekly reference: average each full week of the result, and rescale by
     the median of (reference / that average). A week is the 7 days starting on
     the reference's own date, so Sunday and Monday weeks both work.

Error figures (percent):
  overlap error  how far two files still disagree on the days they share
  weekly error   how far the weekly means are from the reference (only with one)
Both are consistency checks. Neither is a measurement against true interest.

Without a weekly reference the result is in the first file's units, and can pass 100.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATE_COLUMNS = ("day", "week", "date", "time")


class StitchError(Exception):
    """The input cannot be joined into a series worth trusting."""


def load_trends_csv(path: str, dayfirst: bool = False) -> pd.DataFrame:
    """Load a Trends multiTimeline CSV (or any date + numbers CSV), indexed by date."""
    for skip in (0, 1, 2, 3):
        try:
            df = pd.read_csv(path, skiprows=skip, dtype=str, encoding="utf-8-sig")
        except (pd.errors.ParserError, pd.errors.EmptyDataError):
            continue
        date_col = next((c for c in df.columns if c.strip().lower() in DATE_COLUMNS), None)
        if date_col is None:
            continue
        df = df.rename(columns={date_col: "date"})
        df["date"] = pd.to_datetime(df["date"], errors="coerce", dayfirst=dayfirst)
        df = df.dropna(subset=["date"]).set_index("date").sort_index()
        for col in df.columns:
            # "<1" means a value between 0 and 1
            df[col] = pd.to_numeric(df[col].str.replace("<1", "0.5", regex=False), errors="coerce")
        # "TERM: (Country)" -> "TERM"
        df.columns = [c.split(":")[0].strip() for c in df.columns]
        # pytrends exports add a True/False flag, not a search term
        df = df.drop(columns=[c for c in df.columns if c.lower() == "ispartial"])
        if df.empty or not len(df.columns):
            break
        if df.columns.duplicated().any():
            raise StitchError(f"{path}: two columns for the same term (one per country?). "
                              "Use one file per country")
        if (df.index != df.index.normalize()).any():
            raise StitchError(f"{path}: hourly data, but this joins daily files")
        if df.index.duplicated().any():
            raise StitchError(f"{path}: the same date appears twice")
        return df
    raise StitchError(f"{path}: no date column with data under it")


def stitch(chunks: list[pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Put every chunk on the first chunk's scale; return the series and quality."""
    if not chunks:
        raise StitchError("no chunks provided")
    chunks = sorted(chunks, key=lambda c: c.index.min())
    terms = list(chunks[0].columns)
    for chunk in chunks[1:]:
        if set(chunk.columns) != set(terms):
            raise StitchError(f"files hold different terms: {terms} and {list(chunk.columns)}")

    ratios: dict[str, list[float]] = {t: [] for t in terms}
    gaps: dict[str, list[np.ndarray]] = {t: [] for t in terms}
    aligned = [chunks[0][terms].astype(float)]

    for i, chunk in enumerate(chunks[1:], start=1):
        so_far = pd.concat(aligned).groupby(level=0).mean()
        curr = chunk[terms].astype(float).copy()
        overlap = so_far.index.intersection(curr.index)
        for t in terms:
            a, b = so_far.loc[overlap, t], curr.loc[overlap, t]
            mask = (a > 0) & (b > 0)
            if not mask.any():
                raise StitchError(
                    f"file {i + 1} (from {curr.index.min().date()}) shares no day above zero "
                    f"with the files before it for {t!r}, so its scale is unknown"
                )
            if mask.sum() < 3:
                print(f"WARN: only {int(mask.sum())} usable shared days for {t!r} at file {i + 1}",
                      file=sys.stderr)
            ratio = float(np.median(a[mask] / b[mask]))
            # `so_far` is already on the first file's scale, so this one ratio
            # is the whole correction. Do not multiply earlier ratios in again.
            # (Fix first made by @kate-wheatley in the Cloud Run copy.)
            curr[t] = curr[t] * ratio
            ratios[t].append(ratio)
            both = curr.loc[overlap, t][mask]
            gaps[t].append((2 * (both - a[mask]).abs() / (both + a[mask])).to_numpy())
        aligned.append(curr)

    merged = pd.concat(aligned).groupby(level=0).mean().sort_index()
    quality = {}
    for t in terms:
        all_gaps = np.concatenate(gaps[t]) if gaps[t] else np.array([])
        quality[t] = {
            "n_joins": len(ratios[t]),
            "median_ratio": float(np.median(ratios[t])) if ratios[t] else 1.0,
            "std_ratio": float(np.std(ratios[t])) if ratios[t] else 0.0,
            "overlap_error_pct": float(100 * np.median(all_gaps)) if all_gaps.size else None,
            "worst_join_pct": float(100 * max(np.median(g) for g in gaps[t])) if gaps[t] else None,
        }
    return merged, quality


def _means_for_reference_weeks(daily: pd.Series, starts: pd.DatetimeIndex) -> pd.Series:
    """Mean of each 7-day week starting on a reference date; only weeks with all 7 days."""
    out = {}
    for start in starts:
        week = daily.loc[start:start + pd.Timedelta(days=6)].dropna()
        if len(week) == 7:
            out[start] = week.mean()
    return pd.Series(out, dtype=float)


def calibrate_to_weekly(daily: pd.DataFrame, weekly_ref: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Rescale the stitched series so its full weeks match the weekly reference."""
    missing = [t for t in daily.columns if t not in weekly_ref.columns]
    if missing:
        raise StitchError(f"the weekly reference has no column for {missing}; it has {list(weekly_ref.columns)}")
    spacing = weekly_ref.index.to_series().diff().dropna().dt.days
    if spacing.empty or spacing.median() != 7:
        raise StitchError("the reference is not weekly: its dates are not 7 days apart")

    calibrated, quality = daily.copy(), {}
    for t in daily.columns:
        means = _means_for_reference_weeks(daily[t], weekly_ref.index)
        ref = weekly_ref[t].reindex(means.index)
        mask = (means > 0) & (ref > 0)
        if not mask.any():
            raise StitchError(f"no full week of {t!r} overlaps the weekly reference")
        means, ref = means[mask], ref[mask]
        scalar = float(np.median(ref / means))
        calibrated[t] = daily[t] * scalar
        quality[t] = {
            "scalar": scalar,
            "n_weeks_used": int(mask.sum()),
            "weekly_error_pct": float(100 * ((means * scalar - ref).abs() / ref).median()),
            "daily_weekly_corr": float(means.corr(ref)) if len(means) > 1 else float("nan"),
        }
    return calibrated, quality


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", help="overlapping daily CSVs, in any order")
    p.add_argument("--chunks", help="chunks.json from plan_chunks.py, instead of listing files")
    p.add_argument("--reference-weekly", help="one weekly CSV covering the whole range (optional)")
    p.add_argument("--out", required=True, help="output daily CSV")
    p.add_argument("--quality-out", help="write the error and quality figures as JSON")
    p.add_argument("--dayfirst", action="store_true", help="read 03/04/2026 as 3 April")
    args = p.parse_args(argv)
    if bool(args.files) == bool(args.chunks):
        p.error("give either CSV files or --chunks")

    try:
        paths = args.files
        if args.chunks:
            plan = json.loads(Path(args.chunks).read_text())
            if not isinstance(plan, list) or not all(isinstance(c, dict) for c in plan):
                raise StitchError(f"{args.chunks} is not a list of chunks from plan_chunks.py")
            paths = [c.get("filename") or c.get("path") for c in plan]
        missing = [path for path in paths if not path or not Path(path).exists()]
        if missing or not paths:
            raise StitchError(f"missing chunk files: {missing}")

        stitched, stitching = stitch([load_trends_csv(path, args.dayfirst) for path in paths])
        gaps = pd.date_range(stitched.index.min(), stitched.index.max()).difference(stitched.index)
        if len(gaps):
            raise StitchError(f"{len(gaps)} days have no data, first {gaps[0].date()}")
        for t in stitched.columns:
            blank = stitched.index[stitched[t].isna()]
            if len(blank):
                raise StitchError(f"{len(blank)} days have no value for {t!r}, first {blank[0].date()}")

        quality = {"stitching": stitching}
        if args.reference_weekly:
            reference = load_trends_csv(args.reference_weekly, args.dayfirst)
            stitched, quality["calibration"] = calibrate_to_weekly(stitched, reference)
    except (StitchError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    stitched.to_csv(args.out, index_label="date")
    if args.quality_out:
        Path(args.quality_out).write_text(json.dumps(quality, indent=2))

    for t, q in stitching.items():
        line = f"{t}: {q['n_joins']} joins"
        if q["overlap_error_pct"] is not None:
            line += f", overlap error {q['overlap_error_pct']:.1f}% (worst join {q['worst_join_pct']:.1f}%)"
        if "calibration" in quality:
            c = quality["calibration"][t]
            line += (f", weekly error {c['weekly_error_pct']:.1f}% over {c['n_weeks_used']} weeks"
                     f" (r={c['daily_weekly_corr']:.3f})")
        print(line, file=sys.stderr)
    print(f"wrote {args.out} ({len(stitched)} days)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
