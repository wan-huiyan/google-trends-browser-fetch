# Stitching math: why median-ratio

Google Trends normalizes every query to its own 0-100 range. The max of whatever you selected becomes 100. This means:
- Two independent downloads of the same term over different date ranges are on **different scales**.
- Any chunk's Black-Friday spike-of-100 is not comparable to the neighboring chunk's 100 unless both spikes are actually the same.

To join chunks into a single consistent series, we need to rescale every chunk except the first so that chunks agree on their overlap region.

## Why median-ratio, not OLS

Take the files in date order. For each new file with shared days `O`:

```
ratio = median( series_so_far[O] / chunk_curr[O] )
chunk_curr = chunk_curr * ratio
```

`series_so_far` is already on the first file's scale, so this one ratio is the whole
correction. Multiplying earlier ratios in as well would scale a file twice (a bug
in releases before 2.0.0, from the third file on).

Alternatives considered and rejected:

| Approach | Problem |
|---|---|
| OLS linear fit `curr = a·prev + b` | Two free parameters overfit short overlaps; injects a baseline shift that isn't really there. |
| Mean ratio | Sensitive to outliers (a single Black-Friday spike dominates). |
| Max ratio | Extremely outlier-sensitive by construction. |
| L2-optimal single scalar | Same sensitivity as mean, plus it's scale-dependent. |

Median ratio is a single-parameter, scale-invariant, outlier-robust estimator. It's the right default when overlaps are short (~10-15 days) and occasional spikes are expected.

## Zero-handling

Trends reports integer 0-100 and `<1` for very low values. Zeros in a ratio denominator explode. Two standard fixes:

1. **Mask**: drop overlap days where either chunk is 0. Simple, correct, and is what `stitch_daily.py` does.
2. **Floor**: treat `<1` and 0 as 0.5. Keeps more overlap days but may bias the ratio if one chunk has many near-zero values.

For rarely-searched terms (daily values typically ≤ 5), many zeros are possible and the ratio becomes unstable. The script warns when fewer than 3 shared days are usable, and stops when none are.

## Calibration step

Chain-stitching fixes relative scales but the whole series is still in the first
file's units. To put it on a known scale, download a single weekly reference
covering the whole range and apply one scalar per term:

```
week_mean[d] = mean(stitched_daily[d .. d+6])    for each reference date d, full weeks only
scalar       = median( weekly_ref[d] / week_mean[d] )
calibrated   = stitched_daily * scalar
```

The 7 days are counted from the reference's own date, so it does not matter whether
its weeks start on Sunday or Monday.

One scalar changes the level, not the shape: it does not reduce day-to-day error.

## Quality figures

- **`overlap_error_pct`**: median, over shared days, of `2 * |new - so_far| / (new + so_far)`
  after scaling. `worst_join_pct` is the worst single join.
- **`weekly_error_pct`**: median `|week_mean * scalar - weekly_ref| / weekly_ref`.
- **`daily_weekly_corr`**: correlation of the weekly means with the reference.
  Close to 1 when the join is right.
- **`std_ratio`**: spread of the join ratios. Ratios differ whenever windows have
  different peaks, so this is not an error measure.

The first two are consistency checks. They are not measured against true interest,
which nobody outside Google has.

## When not to bother

If your model already uses weekly seasonality (e.g., BSTS `nseasons=7`), weekly-interpolated-to-daily adds ~nothing. The model can infer day-of-week effects from the target variable itself. Daily stitched is worth the effort only when:

1. The signal has genuine within-week variation that's exogenous to the target, and
2. The target variable might respond at daily granularity to that variation.

Classic case: search-interest in a category (shoes) as a proxy for category-wide demand, controlling for the brand's own activity. Within-week daily wiggles reflect real demand fluctuations.
