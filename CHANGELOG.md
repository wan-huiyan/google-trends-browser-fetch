# Changelog

- **v2.0.1** (2026-12-24) — first test on real Google Trends downloads: `examples/compare_real.py`, with the
  eight files it uses and a chart. The skill now checks that each file arrived before fetching the next: in
  that download run, clicks made before the chart was drawn gave no file and no error. No change to the scripts.

- **v2.0.0** (2026-12-23) — `stitch_daily.py` is the main tool. Fixed: from the third
  file on, each file was scaled twice (@kate-wheatley had already fixed this in
  the Cloud Run copy; the fix here follows hers).
  Fixed: weekly calibration could compare a week with the one before it. Takes plain
  CSV paths from any fetcher; the weekly reference is optional; reports overlap and
  weekly error; refuses input it cannot join, blank days and hourly files. Added tests and a comparison on
  synthetic data. Fixed the clone install.

- **v1.2.0** (2026-05-07) — **related-queries companion service**, built by [@omarelalfy567](https://github.com/omarelalfy567). Adds a sibling Cloud Run service (`FUNCTION_TARGET=run_related_queries_job`) that scrapes RISING + TOP related queries for every tracked term as a point-in-time Playwright snapshot and upserts to `05_related_queries` in BigQuery. BQ-driven term discovery (reads from `03_trends_daily` — no extra config when terms change), signed-in session reuse via `create_storage_state.py`, and single-session download of both tables per term. 4 files, ~1.2k lines.
- **v1.1.0** (2026-04-30) — **major new capability: Path 2 (scheduled, headless) via Cloud Run + Cloud Scheduler**, designed and built end-to-end by [@kate-wheatley](https://github.com/kate-wheatley) ([#1](https://github.com/wan-huiyan/google-trends-browser-fetch/pull/1) — 13 files, ~2.9k lines). Adds the `cloud-run-google-trends-scraper/` service: containerised headless-Playwright pipeline, HTTP entrypoint via Functions Framework, `full` (date-range refresh) and `daily` (rolling-lookback incremental upsert) modes, BigQuery sinks for daily / weekly-reference / stitching-quality with auto-backfill for first-seen terms, scheduler-friendly per-term invocation via `X-Trends-Query-Term` header, dual table-id resolution, optional GCS artifact archival, and a pluggable BQ-or-CSV weekly reference. Promotes the skill from a one-off interactive workflow to a hands-off scheduled production pipeline. Also collapses the prior three interactive sub-paths (A/B/C) into a single Path 1 (attended Chrome, multiple drivers) and drops the manual-only path from the table.
- **v1.0.0** (2026-04-21) — initial release: interactive browser download, chunk planning, stitching and a synthetic demo image.
