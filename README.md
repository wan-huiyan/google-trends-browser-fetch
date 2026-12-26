<h1 align="center"><img src="docs/readme/banner.svg" width="100%" alt="google-trends-browser-fetch"/></h1>

<p align="center">
  <img src="docs/readme/how-it-works.svg" width="720" alt="A small film with real data. Three short Google Trends downloads for ice cream hang like knitted pieces, each scaled so that its own top is 100. A sheep slides them together by date and they do not meet. Where two pieces share 7 days, it stretches the next one until it matches. Then it knits all three into one long scarf, a single daily series, and the script prints: 2 joins, overlap error 0.3 percent, worst join 0.3 percent."/>
  <br/><sub>Real downloads and real output, kept to 86 days so that <a href="#the-check">the join could be checked against a single download</a>.</sub>
</p>

<p align="center">
  <a href="https://github.com/wan-huiyan/google-trends-browser-fetch/releases"><img src="https://img.shields.io/github/v/release/wan-huiyan/google-trends-browser-fetch" alt="GitHub release"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/wan-huiyan/google-trends-browser-fetch" alt="license"/></a>
  <a href="https://github.com/wan-huiyan/google-trends-browser-fetch/commits"><img src="https://img.shields.io/github/last-commit/wan-huiyan/google-trends-browser-fetch" alt="last commit"/></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9--3.12-yellow" alt="Python 3.9 to 3.12"/></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude_Code-skill-orange" alt="Claude Code skill"/></a>
</p>

> **Join short Google Trends downloads into one long daily series, and see how well they fit.** For modellers who need daily search interest over
> months or years.

Google Trends gives **daily** data only for windows under 90 days, and scales each
window to its own peak. This puts overlapping downloads on one scale and reports how
far they still disagree on the days they share. It takes CSVs from any fetcher.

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

<img src="docs/readme/yarn.svg" width="100%" alt=""/>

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

<img src="docs/readme/yarn.svg" width="100%" alt=""/>

## Fetching the files through a browser (optional)

The skill can drive Chrome to download the CSVs. This is one way to get them; any
other fetcher, or downloading by hand, works too. `pytrends` is archived, and
Google's official Trends API was a limited alpha when last checked (April 2026).

### Attended or scheduled

There are two paths. Both join overlapping files by median ratio; the difference is whether a person has to be at the laptop.

| Path | What it is | When to use |
|---|---|---|
| **1. Interactive (attended)** | A signed-in Chrome session on your laptop, driven by an LLM or a local script. Drivers: Claude-in-Chrome, Browser MCP, chrome-devtools-mcp, or a local Playwright run. | One-off analysis, ad-hoc exploration, when you want to inspect each download. |
| **2. Scheduled (headless)** | Headless Playwright in a Cloud Run container, triggered per-term by Cloud Scheduler, upserting into BigQuery. No laptop required. | Recurring refresh into a warehouse; production pipelines; nightly dashboards. |

[![Pipeline overview — animated, interactive Path 1 + scheduled Path 2 by @kate-wheatley](https://raw.githubusercontent.com/wan-huiyan/google-trends-browser-fetch/main/docs/pipeline-flow.gif?v=1)](https://raw.githubusercontent.com/wan-huiyan/google-trends-browser-fetch/main/docs/pipeline-pixel-animated.svg?v=1)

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

### One-time Chrome setup before the first multi-file fetch

Chrome blocks the 2nd download from a site by default. Without this change, only the first chunk arrives and the rest silently fail. Flip this once:

**Chrome → Settings → Privacy and security → Site settings → Additional permissions → Automatic downloads →** select **"Sites can ask to automatically download multiple files"**.

Or, tighter: the first time Chrome blocks a download you'll see a small icon in the URL bar — click it and choose "Always allow trends.google.com to download multiple files".

This applies to Path 1. Path 2 runs headless in a container and downloads to a writable directory inside the image.

### Cursor and other editors

Cursor doesn't have Anthropic's Claude-in-Chrome extension, but a generic browser MCP fills the gap. Full setup in ~5 minutes:

**1. Copy the skill folder** as under [Install](#install), to `~/.cursor/skills/google-trends-browser-fetch`.

**2. Install a browser MCP** (pick one):

- **Recommended: [Browser MCP](https://browsermcp.io/)** — uses your signed-in Chrome session, which Google Trends rate-limits later than an anonymous one.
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

<img src="docs/readme/yarn.svg" width="100%" alt=""/>

<a id="path-2-scheduled-production-cloud-run--cloud-scheduler"></a>

## Scheduled service (Cloud Run, deployed separately)

Path 2 is a separate service that you deploy yourself from a clone of this
repository. **Installing the plugin or copying the skill folder does not include it.**

> **Huge shoutout to [@kate-wheatley](https://github.com/kate-wheatley)**, who designed and built this entire path in [PR #1](https://github.com/wan-huiyan/google-trends-browser-fetch/pull/1) — promoting the skill from a one-off interactive workflow into a hands-off scheduled production pipeline. The 12-file service below is hers end to end: container, HTTP entrypoint, BQ upsert design, scheduling pattern, and all the env-driven configuration plumbing.

> **And a big shoutout to [@omarelalfy567](https://github.com/omarelalfy567)**, who built the related-queries companion on top — a parallel Playwright scraper that pulls RISING + TOP related queries for every tracked term and upserts them to BigQuery as a sibling Cloud Run service. 4 files, ~1.2k lines, all the scraping logic his own.

For unattended, scheduled scraping, the [`cloud-run-google-trends-scraper/`](cloud-run-google-trends-scraper/) directory ships a Cloud Run service that runs the same chunking + stitching pipeline inside a container with headless Playwright, then upserts results into BigQuery. One Cloud Scheduler job per term calls the service URL and passes the term in a header.

- **Two run modes.** `full` fetches an explicit `START_DATE` to `END_DATE`. `daily` (alias `incremental`) fetches a rolling lookback ending at `TRENDS_AS_OF_DATE` (or today, UTC), replaces those days in BigQuery and keeps the older history. A term seen for the first time gets its full history from `TRENDS_WEEKLY_START`.
- **BigQuery tables.** Weekly reference, stitched daily series and stitching quality, created on the first run.
- **Optional files.** The chunk CSVs, the stitched series and the quality JSON of every run, under `gs://<bucket>/runs/<RUN_ID>/`.
- **Related queries.** A second Cloud Run service from the same image (`FUNCTION_TARGET=run_related_queries_job`) reads the tracked terms from `03_trends_daily`, takes a snapshot of the RISING and TOP related queries for each, and upserts to `05_related_queries`.

**Quick deploy** (the main settings are in [`cloud-run-google-trends-scraper/.env.example`](cloud-run-google-trends-scraper/.env.example)):

```bash
cd cloud-run-google-trends-scraper
gcloud run deploy google-trends-scraper \
  --source=. \
  --region=europe-west2 \
  --concurrency=1 \
  --set-env-vars=PROJECT_ID=...,DATASET_ID=google_trends,TRENDS_GEO=GB,TRENDS_HL=en-GB
```

Set `START_DATE` and `END_DATE` as well, or `TRENDS_RUN_MODE=daily`: with neither, the job stops. Then create one Cloud Scheduler job per term, with HTTP target = the service URL and a custom header `X-Trends-Query-Term: <your term>`.

<details>
<summary><strong>Design choices worth calling out</strong> (4 in the main service, 3 in the related-queries companion)</summary>

**Main service**, all credit to @kate-wheatley:

- **Refreshes without wiping history.** The lookback window has to be long enough for the stitching overlaps; the service warns when it is under 35 days. Running it twice gives the same table. This is tricky to get right with data that arrives in chunks, each on its own scale.
- **New terms fill themselves in.** A term in `TRENDS_TERMS` with no rows in BigQuery gets a full backfill from `TRENDS_WEEKLY_START`, while existing terms stay on the cheap rolling lookback.
- **One term per call.** The `X-Trends-Query-Term` header (the name is matched in any case, and has aliases) lets one Cloud Run service back any number of Scheduler jobs. `concurrency=1` keeps the settings of two calls apart.
- **Two ways to name a table.** Every BigQuery table variable takes either a full `project.dataset.table` or a bare table id that is combined with `PROJECT_ID` and `DATASET_ID`, so the same image works across dev and prod. With `STITCH_WEEKLY_REF_SOURCE=bq` the calibration step reads its weekly reference from the BigQuery table.

**Related-queries companion**, all credit to @omarelalfy567:

- **It finds its terms in BigQuery**, in the existing `03_trends_daily` table, so it needs no list of its own when terms are added or removed.
- **It can reuse a signed-in session.** `create_storage_state.py` saves a Playwright session to JSON (`TRENDS_STORAGE_STATE`), which cuts the 429 rate limits that anonymous Cloud Run sessions meet on Trends almost at once.
- **RISING and TOP in one browser session per term**, as one CSV, with no second call.

</details>

<details>
<summary><strong>What each file does</strong> (all 16 in <code>cloud-run-google-trends-scraper/</code>)</summary>

| File | What it does |
|---|---|
| `main.py` | HTTP entrypoint (`run_trends_job`, Functions Framework): reads the settings and the term header, runs one term at a time in `full` or `daily` mode, uploads the files to GCS |
| `fetch_playwright.py` | Headless browser: opens Trends, downloads the weekly reference and the chunk CSVs, retries on rate limits and captchas |
| `plan_chunks.py`, `stitch_daily.py` | The service's own copies of the planning and stitching scripts, so the image is self-contained |
| `bq_reference_weekly.py` | Loads the weekly reference into BigQuery and reads it back for `STITCH_WEEKLY_REF_SOURCE=bq` |
| `bq_run_outputs.py` | Upserts the daily series and the stitching quality into BigQuery |
| `terms_input.py` | Reads `TRENDS_TERMS` (comma-separated or a JSON array) or `QUERY_TERM`, and hands over one term at a time |
| `Dockerfile`, `requirements.txt`, `project.toml`, `.env.example`, `.dockerignore` | Container build, dependencies, Functions Framework settings, an example of the main settings, files left out of the upload |
| `main_related.py` | HTTP entrypoint of the related-queries companion (`run_related_queries_job`) |
| `fetch_related_queries.py` | Headless browser: one CSV per term with both RISING and TOP; no chunking or stitching |
| `bq_related_queries.py` | Upserts the related queries; creates the table on the first run |
| `create_storage_state.py` | Saves a signed-in session for the related-queries companion |

</details>

<img src="docs/readme/yarn.svg" width="100%" alt=""/>

## Who built what

[@kate-wheatley](https://github.com/kate-wheatley) designed and built Path 2. She was also the first to fix a bug that scaled the third file, and every file after it, twice; version 2.0.0 of the main script follows her fix. [@omarelalfy567](https://github.com/omarelalfy567) built the related-queries companion.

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
- Joins accumulate: the longer the chain, the more the level can drift. For a
  long range, add a weekly reference: the weekly error then shows you the drift, but
  the script does not remove it.
- A browser download can break when Google changes the page.

## Related

- [causal-impact-campaign](https://github.com/wan-huiyan/causal-impact-campaign):
  causal impact estimation that can use a daily Trends series as a covariate.
- How the join works: [references/stitching-math.md](plugins/google-trends-browser-fetch/references/stitching-math.md).

## Dependencies

| For | What | Required? | If missing |
|---|---|---|---|
| Joining | Python 3.9+ with pandas + numpy | Yes | Daily stitching does not work |
| Redrawing the charts here | matplotlib | Optional | |
| Path 1 | Local Chrome or Edge | Yes | Brave/Arc/Firefox not supported by Claude-in-Chrome; fall back to a local Playwright script |
| Path 1 | A driver: Claude-in-Chrome / Browser MCP / chrome-devtools-mcp / local Playwright | One of them | See the [driver table](#attended-or-scheduled) above |
| Path 1 | Signed-in Google account in the browser | Strongly recommended | Anonymous sessions rate-limit faster |
| Path 2 | GCP project with Cloud Run + Cloud Scheduler enabled | Yes | Path 2 won't deploy |
| Path 2 | BigQuery dataset | Yes | Service runs but has nowhere to upsert |
| Path 2 | GCS bucket | Optional | Per-run chunk CSVs and quality JSON aren't kept (BigQuery still gets the final series) |
| Path 2, related queries | A saved signed-in session (`TRENDS_STORAGE_STATE`) | Optional | Anonymous container sessions hit rate limits sooner |

History and credits: [CHANGELOG.md](CHANGELOG.md). Licence: [MIT](LICENSE) © 2026 Huiyan Wan
