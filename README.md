# google-trends-browser-fetch

[![license](https://img.shields.io/github/license/wan-huiyan/google-trends-browser-fetch)](LICENSE)
[![last commit](https://img.shields.io/github/last-commit/wan-huiyan/google-trends-browser-fetch)](https://github.com/wan-huiyan/google-trends-browser-fetch/commits)
[![python](https://img.shields.io/badge/python-3.9--3.12-yellow)](https://www.python.org/)
[![Claude Code](https://img.shields.io/badge/Claude_Code-skill-orange)](https://claude.com/claude-code)

Google Trends gives **daily** data only for windows under 90 days, and scales each
window to its own peak. This joins overlapping downloads into **one long daily
series** and reports how well they fit. For modellers who need daily search
interest over months or years. It takes CSVs from any fetcher.

## The check

**Real downloads.** Two everyday terms, United Kingdom, 1 May to 25 July 2025. Each
was downloaded once as a whole (86 days, short enough for Trends to give daily values)
and again as three shorter files that share 7 days. Mean error of the joined files
against the single download:

| Term | Simple join | `stitch_daily.py` | Overlap error the script reports |
|---|---|---|---|
| sunscreen | 3.8% | 0.7% | 0.5% |
| ice cream | 7.7% | 0.4% | 0.3% |

![Real downloads: simple join against stitch_daily.py](docs/real-stitching.png)

`python3 examples/compare_real.py` reproduces it from the
[eight files](examples/real-trends/). It is a small test: two popular terms, one
country, three files, all downloaded within ten minutes. Rare terms are noisier, and over a
year small errors can add up from file to file.

**Synthetic data with a known answer** (not Google data) covers the longer case: 20
random series of 364 days, cut into overlapping 75-day files, rescaled to 0-100 and
rounded as Trends does. "Sampling noise" is how differently each file sees the same
days. Mean error against the true daily series, median of the 20:

| Sampling noise | Simple join | `stitch_daily.py` | Overlap error the script reports |
|---|---|---|---|
| none (rounding only) | 17.9% | 0.4% | 0.3% |
| 5% | 18.1% | 4.1% | 4.6% |
| 10% | 18.0% | 8.1% | 9.0% |

`python3 examples/compare.py` reproduces it ([output](examples/compare-output.txt),
[chart](docs/demo-stitching.png)). In both tests each method gets one overall scale,
since Trends never gives the real level. The noise levels are assumptions, not a
measurement of Trends.

## Use

```bash
pip install pandas numpy
python3 plugins/google-trends-browser-fetch/scripts/stitch_daily.py chunk_*.csv --out daily.csv
```

Add `--reference-weekly weekly.csv` (one download covering the whole range) to put
the result on that scale and get a weekly error. A weekly reference changes the
level, not the shape. Each CSV needs a date column and one number column per term.
Adjacent files must share days.

To plan the windows and their Trends links:

```bash
python3 plugins/google-trends-browser-fetch/scripts/plan_chunks.py \
  --start 2024-09-29 --end 2026-03-15 --geo GB --terms "nike,running shoes" > chunks.json
```

Quote `--terms`: without quotes the shell splits `running shoes` and the command fails.

Or ask Claude: "I need daily Google Trends data for these terms from September to
March."

## Install

```bash
/plugin marketplace add wan-huiyan/google-trends-browser-fetch
/plugin install google-trends-browser-fetch@wan-huiyan-google-trends-browser-fetch
```

Or copy the skill folder:

```bash
git clone --depth 1 https://github.com/wan-huiyan/google-trends-browser-fetch.git /tmp/google-trends-browser-fetch
mkdir -p ~/.claude/skills && cp -R /tmp/google-trends-browser-fetch/plugins/google-trends-browser-fetch ~/.claude/skills/google-trends-browser-fetch
```

## Fetching the files through a browser (optional)

The skill can drive Chrome to download the CSVs. This is one way to get them; any
other fetcher, or downloading by hand, works too. `pytrends` is archived, and
Google's official Trends API was a limited alpha when last checked (April 2026).

### One-time Chrome setup before the first multi-file fetch

Chrome blocks the 2nd download from a site by default. Without this change, only the first chunk arrives and the rest silently fail. Flip this once:

**Chrome → Settings → Privacy and security → Site settings → Additional permissions → Automatic downloads →** select **"Sites can ask to automatically download multiple files"**.

Or, tighter: the first time Chrome blocks a download you'll see a small icon in the URL bar — click it and choose "Always allow trends.google.com to download multiple files".

This applies to Path 1 (interactive) — Path 2 runs headless in a container and downloads to a writable directory inside the image.

### Cursor and other editors

Cursor doesn't have Anthropic's Claude-in-Chrome extension, but a generic browser MCP fills the gap. Full setup in ~5 minutes:

**1. Copy the skill folder** as under [Install](#install), to `~/.cursor/skills/google-trends-browser-fetch`.

**2. Install a browser MCP** (pick one):

- **Recommended: [Browser MCP](https://browsermcp.io/)** — uses your signed-in Chrome session, so Google Trends rate limits don't bite on multi-chunk fetches.
  1. Install the [Browser MCP Chrome extension](https://chromewebstore.google.com/detail/browser-mcp-automate-your/bjfgambnhccakkhmkepdoekmckoijdlc)
  2. Add to `.cursor/mcp.json` (or via `Cursor Settings → Tools → New MCP Server`):
     ```json
     {
       "mcpServers": {
         "browsermcp": {
           "command": "npx",
           "args": ["@browsermcp/mcp@latest"]
         }
       }
     }
     ```
  3. Open the extension popup → click **Connect** once to bind it to the MCP server.

- **Alternative: [chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp)** — no extension required (launches its own Chrome via Puppeteer). Anonymous session means you'll hit Trends rate limits faster on 5+ chunk fetches. Config:
   ```json
   {
     "mcpServers": {
       "chrome-devtools": {
         "command": "npx",
         "args": ["-y", "chrome-devtools-mcp@latest"]
       }
     }
   }
   ```

**3. Restart Cursor** and ask it to fetch Trends data — it'll pick up the skill and drive the browser through whichever MCP you installed. The scripts (`plan_chunks.py`, `stitch_daily.py`) are Python and work identically regardless of which browser-automation path you chose.

### Attended or scheduled

There are two paths. Both join overlapping files by median ratio; the difference is whether a person has to be at the laptop.

| Path | What it is | When to use |
|---|---|---|
| **1. Interactive (attended)** | A signed-in Chrome session on your laptop, driven by an LLM or a local script. Drivers: Claude-in-Chrome, Browser MCP, chrome-devtools-mcp, or a local Playwright run. | One-off analysis, ad-hoc exploration, when you want to inspect each download. |
| **2. Scheduled (headless)** | Headless Playwright in a Cloud Run container, triggered per-term by Cloud Scheduler, upserting into BigQuery. No laptop required. | Recurring refresh into a warehouse; production pipelines; nightly dashboards. |

**Terms per URL.** Path 1 allows up to five terms in one URL, so they share a scale. The Path 2 service uses one term per URL. The two paths carry separate copies of the stitching script; the Path 2 copy does not report the overlap and weekly errors. See [SKILL.md](plugins/google-trends-browser-fetch/SKILL.md) for Path 1 setup and the [scheduled service below](#scheduled-service-cloud-run-deployed-separately) for the headless Cloud Run service.

<details>
<summary><strong>Within Path 1: which driver fits my setup?</strong> (API keys, Bedrock/Vertex, Cursor — verified April 2026)</summary>

The Anthropic-first-party "Claude in Chrome" extension has specific gating. If you hit a "not available" message, check the table below — then fall back to Browser MCP / chrome-devtools-mcp, which covers the gaps.

| Your setup | Claude-in-Chrome? | What to use |
|---|---|---|
| Claude Code **CLI** (`claude --chrome`) + Pro/Max/Team/Enterprise plan | ✅ Yes — primary documented path | Claude-in-Chrome |
| Claude Code **VS Code extension** + paid plan | ✅ Yes | Claude-in-Chrome |
| Claude **desktop app** + paid plan | ✅ Yes (⚠️ [known conflict](https://github.com/anthropics/claude-code/issues/46869): if desktop + CLI both registered, desktop wins and CLI errors "extension not connected") | Claude-in-Chrome |
| **Cursor / Windsurf / other IDEs** | ❌ No — Anthropic-specific extension | Browser MCP / chrome-devtools-mcp |
| **Anthropic API key / console credits / pay-as-you-go** | ❌ Explicitly excluded from Claude-in-Chrome | Browser MCP / chrome-devtools-mcp |
| **Bedrock / Vertex AI / Microsoft Foundry** | ❌ Explicitly excluded — [need separate claude.ai account](https://code.claude.com/docs/en/chrome) | Browser MCP, or a separate claude.ai account |
| **Brave / Arc / other Chromium** browsers | ❌ Only Chrome + Edge supported | Install Chrome, or use a local Playwright script |
| **WSL** (Windows Subsystem for Linux) | ❌ Not supported | Local Playwright script |

Sources: [Claude Code Chrome docs](https://code.claude.com/docs/en/chrome), [claude.com/claude-for-chrome](https://claude.com/claude-for-chrome). Requirements verified April 2026 — check the official docs for the current state before assuming.

</details>

## Scheduled service (Cloud Run, deployed separately)

Path 2 is a separate service that you deploy yourself from a clone of this
repository. **Installing the plugin or copying the skill folder does not include it.**

> **Huge shoutout to [@kate-wheatley](https://github.com/kate-wheatley)**, who designed and built this entire path in [PR #1](https://github.com/wan-huiyan/google-trends-browser-fetch/pull/1) — promoting the skill from a one-off interactive workflow into a hands-off scheduled production pipeline. The 13-file service below is hers end to end: container, HTTP entrypoint, BQ upsert design, scheduling pattern, and all the env-driven configuration plumbing.

> **And a big shoutout to [@omarelalfy567](https://github.com/omarelalfy567)**, who built the related-queries companion on top — a parallel Playwright scraper that pulls RISING + TOP related queries for every tracked term and upserts them to BigQuery as a sibling Cloud Run service. 4 files, ~1.2k lines, all the scraping logic his own.

For unattended, scheduled scraping, the [`cloud-run-google-trends-scraper/`](cloud-run-google-trends-scraper/) directory ships a Cloud Run service that runs the same chunking + stitching pipeline inside a container with headless Playwright, then upserts results into BigQuery. Designed for one query term per invocation (one `q` per URL).

**What it gives you:**

- **HTTP entrypoint** (`run_trends_job`, Functions Framework) — Cloud Scheduler hits the service URL once per term, passing the term in a custom header (`X-Trends-Query-Term`).
- **Two run modes**:
  - `full` — explicit `START_DATE` / `END_DATE`, full refresh.
  - `daily` (alias `incremental`) — rolling lookback ending at `TRENDS_AS_OF_DATE` (or today, UTC). BigQuery upserts new days without wiping history. First-seen terms get auto-backfilled from `TRENDS_WEEKLY_START` for full history.
- **BigQuery sinks** — weekly reference, daily stitched, and stitching-quality tables (auto-created on first run).
- **Optional GCS artifacts** — full per-run output (chunk CSVs, stitched daily, quality JSON) under `gs://<bucket>/runs/<RUN_ID>/`.
- **Per-term parallelism** — run one Cloud Scheduler job per term; recommended `Cloud Run concurrency = 1` so per-request env overrides don't overlap.
- **Related-queries companion service** — same image, second Cloud Run service (`FUNCTION_TARGET=run_related_queries_job`), built by [@omarelalfy567](https://github.com/omarelalfy567). Reads tracked terms from `03_trends_daily`, scrapes RISING + TOP related queries for each as a point-in-time Playwright snapshot, and upserts to `05_related_queries`. No extra term config needed.

**Quick deploy** (full env reference in [`cloud-run-google-trends-scraper/.env.example`](cloud-run-google-trends-scraper/.env.example)):

```bash
cd cloud-run-google-trends-scraper
gcloud run deploy google-trends-scraper \
  --source=. \
  --region=europe-west2 \
  --concurrency=1 \
  --set-env-vars=PROJECT_ID=...,DATASET_ID=google_trends,TRENDS_GEO=GB,TRENDS_HL=en-GB
```

Then create one Cloud Scheduler job per term, with HTTP target = the service URL and a custom header `X-Trends-Query-Term: <your term>`.

**When to use Path 2 vs Path 1:** use Path 2 when you need recurring data (e.g. nightly refresh into a warehouse for a BSTS pipeline). Use Path 1 for one-off interactive analysis where you want to inspect each step.

**Design highlights worth calling out** (all credit to [@kate-wheatley](https://github.com/kate-wheatley)):

- **Idempotent incremental refresh** — `daily` mode never wipes history; it computes a rolling lookback window long enough to satisfy the stitching algorithm's overlap requirements, then upserts only new days into BigQuery. This is the right primitive for a scheduled pipeline and is genuinely tricky to get right with chunked, normalised data.
- **First-seen-term auto-backfill** — when a brand-new term appears in `TRENDS_TERMS` and has no rows in BQ, the service silently widens *that term's* window to a full historical backfill from `TRENDS_WEEKLY_START`, while existing terms stay on the cheap rolling lookback. New terms join the dataset without operator intervention.
- **One-term-per-invocation, scheduler-friendly** — the per-request `X-Trends-Query-Term` header (with case-insensitive fallback aliases) lets a single Cloud Run service back N independent Cloud Scheduler jobs (one per term) with `concurrency=1` so per-request env overrides can't race.
- **Dual table-id resolution** — every BQ table env var accepts either a fully-qualified `project.dataset.table` or a bare table id that combines with `PROJECT_ID` + `DATASET_ID`, so the same image works across dev/prod without rewrites.
- **Pluggable weekly reference** — `STITCH_WEEKLY_REF_SOURCE=bq` lets the calibration step reuse a previously-loaded weekly table instead of re-downloading, reducing Trends rate-limit exposure on every run.

**Design highlights (related-queries companion, all credit to [@omarelalfy567](https://github.com/omarelalfy567)):**

- **BQ-driven term discovery** — reads the tracked-term list from the existing `03_trends_daily` table rather than requiring separate configuration, so the related-queries service stays in sync with whatever terms the timeseries pipeline is already tracking. Zero operator overhead when terms are added or removed.
- **Signed-in session reuse** — `create_storage_state.py` saves a Playwright auth session to JSON so the headless scraper can reuse a signed-in browser session across runs, substantially cutting the 429s that anonymous Cloud Run instances hit almost immediately on Trends.
- **Single-session RISING + TOP** — both related-query tables are downloaded in one Playwright browser session per term; no second invocation needed, keeping the scraper fast and rate-limit-friendly.

**Path 2 — Cloud Run service** (under [`cloud-run-google-trends-scraper/`](cloud-run-google-trends-scraper/), all by [@kate-wheatley](https://github.com/kate-wheatley)):

- **`main.py`** — Functions Framework HTTP entrypoint (`run_trends_job`); parses env / headers, dispatches per-term pipeline runs, drives `full` vs `daily` modes, handles GCS artifact upload.
- **`fetch_playwright.py`** — headless Playwright driver that navigates Trends, plans clicks, downloads chunk CSVs, retries on rate-limit / captcha, and persists each download with provenance.
- **`plan_chunks.py`** / **`stitch_daily.py`** — the service's own copies of the chunking and stitching scripts, so the image is self-contained.
- **`bq_reference_weekly.py`** — loads / refreshes the weekly-reference table in BigQuery; supports the `STITCH_WEEKLY_REF_SOURCE=bq` calibration mode so subsequent runs don't have to re-download it.
- **`bq_run_outputs.py`** — idempotent upsert of `trends_daily` and `stitch_quality` into BigQuery; auto-creates tables on first run, never wipes history.
- **`terms_input.py`** — resolves `TRENDS_TERMS` (CSV string or JSON array) and per-request `X-Trends-Query-Term` header; enforces one-`q`-per-URL.
- **`Dockerfile`**, **`requirements.txt`**, **`project.toml`**, **`.env.example`**, **`.dockerignore`** — container build, deps, Functions Framework manifest, full env reference, and a sane ignore list for source uploads.

**Related-queries companion** (by [@omarelalfy567](https://github.com/omarelalfy567)):

- **`main_related.py`** — Cloud Run HTTP entrypoint (`run_related_queries_job`); reads tracked terms from `03_trends_daily`, runs the Playwright scraper for each, and upserts to `05_related_queries`. Deploy alongside `main.py` with `FUNCTION_TARGET=run_related_queries_job` on a separate Cloud Run service.
- **`fetch_related_queries.py`** — headless Playwright driver that opens the classic Explore URL per term and downloads both RISING and TOP related-queries tables as a single CSV per term. No chunking or stitching — it's a point-in-time snapshot.
- **`bq_related_queries.py`** — upserts related-queries rows into `05_related_queries`; auto-creates the table on first run.
- **`create_storage_state.py`** — saves a signed-in Playwright session to JSON (`TRENDS_STORAGE_STATE`) for reuse across runs, reducing 429 rate limits on anonymous headless sessions.

## Who built what

The skill works two ways. **Path 1 — interactive (attended):** you + an LLM + Chrome on your laptop, for one-off analysis. **Path 2 — scheduled (headless):** Cloud Scheduler + Cloud Run + BigQuery, for hands-off nightly refreshes into a warehouse (designed and built by [@kate-wheatley](https://github.com/kate-wheatley)), plus a related-queries companion by [@omarelalfy567](https://github.com/omarelalfy567).

[![Pipeline overview — animated, interactive Path 1 + scheduled Path 2 by @kate-wheatley](https://raw.githubusercontent.com/wan-huiyan/google-trends-browser-fetch/main/docs/pipeline-flow.gif?v=1)](https://raw.githubusercontent.com/wan-huiyan/google-trends-browser-fetch/main/docs/pipeline-pixel-animated.svg?v=1)

<div align="center">

## 💛 Built with love

<a href="https://github.com/wan-huiyan/google-trends-browser-fetch/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=wan-huiyan/google-trends-browser-fetch" alt="contributors" />
</a>

</div>

## Limits

- Does not get round Google's rate limits. Expect captchas in anonymous sessions.
- A series that fits well can still be a poor covariate. Category searches are
  usually independent of one brand's promotions; brand searches usually are not.
- Joins accumulate: the longer the chain, the more the level can drift. Use a
  weekly reference for long ranges.
- A browser download can break when Google changes the page.

## Related

- [causal-impact-campaign](https://github.com/wan-huiyan/causal-impact-campaign):
  causal impact estimation that can use a daily Trends series as a covariate.
- How the join works: [references/stitching-math.md](plugins/google-trends-browser-fetch/references/stitching-math.md).

## Dependencies

**Shared (both paths):**

| | Required? | If missing |
|---|---|---|
| Python 3.9+ with pandas + numpy | Yes, for stitching | Daily stitching does not work |
| matplotlib | Only to redraw the demo image | |
| One run mode (Path 1 attended Chrome, OR Path 2 Cloud Run) | One required | Can't fetch — pick whichever fits your workflow |

**Path 1 — interactive (attended Chrome):**

| | Required? | If missing |
|---|---|---|
| Local Chrome or Edge | Yes | Brave/Arc/Firefox not supported by Claude-in-Chrome; fall back to a local Playwright script |
| A driver: Claude-in-Chrome / Browser MCP / chrome-devtools-mcp / local Playwright | One required | See the [driver table](#attended-or-scheduled) above |
| Signed-in Google account in the browser | Strongly recommended | Anonymous sessions rate-limit faster |

**Path 2 — scheduled (headless Cloud Run):**

| | Required? | If missing |
|---|---|---|
| GCP project with Cloud Run + Cloud Scheduler enabled | Yes | Path 2 won't deploy |
| BigQuery dataset (one for `weekly_reference`, `trends_daily`, `stitch_quality`) | Yes | Service runs but has nowhere to upsert; tables are auto-created on first run |
| GCS bucket | Optional | Without it, per-run chunk CSVs and quality JSON aren't archived (the BQ tables still get the final stitched output) |
| Cookie injection for signed-in headless | Optional | Anonymous container sessions hit rate limits sooner; for high-volume term lists, mount a Google session

History and credits: [CHANGELOG.md](CHANGELOG.md). Licence: [MIT](LICENSE) © 2026 Huiyan Wan
