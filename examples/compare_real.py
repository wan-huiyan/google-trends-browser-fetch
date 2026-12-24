#!/usr/bin/env python3
"""REAL Google Trends downloads: stitch_daily.py against simply joining the files.

    python3 examples/compare_real.py            prints the table
    python3 examples/compare_real.py --image    also writes docs/real-stitching.png

Two everyday terms, United Kingdom, 1 May to 25 July 2025. For each term there is
one download of the whole 86 days (Trends still gives daily values at that length)
and three shorter downloads that overlap by 7 days. The three are joined and
compared with the single download, which Google scaled itself.
"""
import argparse
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "real-trends"
sys.path.insert(0, str(ROOT / "plugins/google-trends-browser-fetch/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stitch_daily  # noqa: E402
import synthetic  # noqa: E402

TERMS = ("sunscreen", "ice cream")


def compare(term: str) -> dict:
    stem = term.replace(" ", "-")
    parts = [str(p) for p in sorted(DATA.glob(f"{stem}_[0-9]_*.csv"))]
    single = stitch_daily.load_trends_csv(str(next(DATA.glob(f"{stem}_full_*.csv")))).iloc[:, 0]
    with tempfile.TemporaryDirectory() as tmp:
        out, quality = Path(tmp) / "daily.csv", Path(tmp) / "quality.json"
        with contextlib.redirect_stderr(io.StringIO()):
            code = stitch_daily.main(parts + ["--out", str(out), "--quality-out", str(quality)])
        if code != 0:
            raise SystemExit(f"stitch_daily failed on {term}")
        stitched = pd.read_csv(out, index_col="date", parse_dates=True).iloc[:, 0]
        report = next(iter(json.loads(quality.read_text())["stitching"].values()))
    naive = pd.concat([stitch_daily.load_trends_csv(p).iloc[:, 0] for p in parts])
    naive = naive[~naive.index.duplicated()].sort_index()
    if not (len(parts) == 3 and len(stitched) == len(naive) == len(single) == 86):
        raise SystemExit(f"{term}: expected 3 files and 86 days in every series")
    return {"single": single, "stitched": stitched, "simple join": naive,
            "stitched_error": synthetic.error_pct(stitched, single),
            "simple_error": synthetic.error_pct(naive, single),
            "overlap_error": report["overlap_error_pct"]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", action="store_true")
    args = parser.parse_args()
    results = {term: compare(term) for term in TERMS}
    print("REAL Google Trends downloads, United Kingdom, 1 May to 25 July 2025 (86 days).")
    print("Mean error against one download of the whole period, after one overall scale is fitted.\n")
    print(f"{'term':<12}{'simple join':>13}{'stitch_daily.py':>18}{'script says: overlap':>23}")
    for term, r in results.items():
        print(f"{term:<12}{r['simple_error']:>12.1f}%{r['stitched_error']:>17.1f}%{r['overlap_error']:>22.1f}%")
    if args.image:
        draw(results)


def draw(results: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 6), sharex=True, sharey="col")
    for col, (term, r) in enumerate(results.items()):
        for row, (name, error, colour) in enumerate((("simple join", "simple_error", "#c0392b"),
                                                     ("stitched", "stitched_error", "#1f7a4d"))):
            ax, series = axes[row][col], r[name]
            scale = float((r["single"] / series).median())
            ax.plot(r["single"].index, r["single"], color="#aaaaaa", lw=3, label="one download of the whole period")
            ax.plot(series.index, series * scale, color=colour, lw=1.3,
                    label="three files, simple join" if row == 0 else "three files, stitch_daily.py")
            ax.set_title(f"\u201c{term}\u201d: mean error {r[error]:.1f}%", loc="left", fontsize=11)
            ax.legend(frameon=False, fontsize=8.5, loc="upper left")
            ax.set_ylim(0, 150)
            ax.spines[["top", "right"]].set_visible(False)
            ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%-d %b"))
            ax.xaxis.set_major_locator(matplotlib.dates.DayLocator(bymonthday=(1, 15)))
    fig.suptitle("Real Google Trends downloads, United Kingdom, 1 May to 25 July 2025", fontsize=10, color="#555555")
    fig.tight_layout()
    fig.savefig(ROOT / "docs/real-stitching.png", dpi=130)


if __name__ == "__main__":
    main()
