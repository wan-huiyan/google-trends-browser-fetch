#!/usr/bin/env python3
"""SYNTHETIC data, known answer: stitch_daily.py against simply joining the files.

    python3 examples/compare.py            prints the table
    python3 examples/compare.py --image    also writes docs/demo-stitching.png
"""
import argparse
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/google-trends-browser-fetch/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stitch_daily  # noqa: E402
import synthetic  # noqa: E402

SEEDS = range(20)
NOISE = (0.0, 0.05, 0.10)


def run_one(seed: int, noise: float, folder: Path):
    """Write the CSVs, run the shipped script on them, and join them naively."""
    real = synthetic.truth(seed)
    paths = []
    for i, chunk in enumerate(synthetic.chunks(real, noise=noise, seed=seed)):
        paths.append(str(folder / f"chunk_{i:02d}.csv"))
        synthetic.write_csv(chunk, paths[-1])
    synthetic.write_csv(synthetic.weekly_reference(real), folder / "weekly.csv", column="Week")

    out = {}
    for name, extra in (("stitched", []), ("calibrated", ["--reference-weekly", str(folder / "weekly.csv")])):
        with contextlib.redirect_stderr(io.StringIO()):
            code = stitch_daily.main(paths + extra + ["--out", str(folder / f"{name}.csv"),
                                                      "--quality-out", str(folder / f"{name}.json")])
        if code != 0:
            raise SystemExit(f"stitch_daily failed on seed {seed}")
        out[name] = pd.read_csv(folder / f"{name}.csv", index_col="date", parse_dates=True)[synthetic.TERM]

    loaded = [stitch_daily.load_trends_csv(p)[synthetic.TERM] for p in paths]
    # "Simple joining": put the files end to end, keeping the earlier value on shared days.
    naive = pd.concat(loaded)
    out["simple join"] = naive[~naive.index.duplicated()].sort_index()
    quality = json.loads((folder / "calibrated.json").read_text())
    return real, out, quality


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", action="store_true")
    args = parser.parse_args()

    methods = (("simple join", "simple join"), ("stitched", "stitch_daily.py"),
               ("calibrated", "  + weekly reference"))
    print(f"SYNTHETIC data with a known answer, {len(SEEDS)} random series of 364 days in overlapping 75-day files.")
    print("Error against the true daily series after one overall scale is fitted to each method.")
    print("Sampling noise: how differently each file sees the same days, before rounding.\n")
    print(f"{'sampling noise':<16}{'method':<22}{'median':>8}{'worst':>8}{'script says: overlap':>22}{'weekly':>8}")
    for noise in NOISE:
        errors = {name: [] for name, _ in methods}
        overlap, weekly = [], []
        for seed in SEEDS:
            with tempfile.TemporaryDirectory() as tmp:
                real, series, quality = run_one(seed, noise, Path(tmp))
                for name in errors:
                    errors[name].append(synthetic.error_pct(series[name], real))
                overlap.append(quality["stitching"][synthetic.TERM]["overlap_error_pct"])
                weekly.append(quality["calibration"][synthetic.TERM]["weekly_error_pct"])
            if args.image and seed == 1 and noise == 0.05:
                draw(real, series)
        for name, label in methods:
            values = errors[name]
            extra = f"{np.median(overlap):>21.1f}%{np.median(weekly):>7.1f}%" if name == "calibrated" else ""
            print(f"{f'{noise:.0%}':<16}{label:<22}{np.median(values):>7.1f}%{max(values):>7.1f}%{extra}")
        wins = sum(s < n for s, n in zip(errors["stitched"], errors["simple join"]))
        print(f"{'':<16}stitched beat the simple join on {wins} of {len(SEEDS)} series\n")


def draw(real, series) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    for ax, name, title in ((axes[0], "simple join", "Simple join"), (axes[1], "stitched", "stitch_daily.py")):
        estimate = series[name]
        scale = float(np.median(real.loc[estimate.index] / estimate))
        ax.plot(real.index, real.values, color="#999999", lw=2.4, label="true series (synthetic)")
        ax.plot(estimate.index, estimate.values * scale, color="#c0392b" if name == "simple join" else "#1f7a4d",
                lw=1.0, label=title)
        ax.set_title(f"{title}: mean error {synthetic.error_pct(estimate, real):.1f}%", loc="left")
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("SYNTHETIC data with a known answer (not Google data), 5% sampling noise", fontsize=10, color="#555555")
    fig.tight_layout()
    fig.savefig(ROOT / "docs/demo-stitching.png", dpi=130)


if __name__ == "__main__":
    main()
