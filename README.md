# Dashcam Video Query

**Search dashcam footage in plain English: Claude turns the query into filters, domain rules fix its mistakes, and the UI shows every step.**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_19-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Claude on Bedrock](https://img.shields.io/badge/Claude-Amazon_Bedrock-D97757)

**2nd place, MotiveVerse AI Hackathon 2025. Score: 83.2/90 on the hidden test set.**

![Demo: an exclusion query, then a query where a correction rule fires](docs/demos/demo.gif)

*20-second demo: an exclusion query, then a query where a correction rule fires. [Watch the full-quality MP4](docs/demos/demo.mp4).*

## The problem

Retrieve dashcam videos from a 500-video dataset with pre-extracted features, using natural-language queries such as:

- "Show t-bone collisions but exclude silver vehicles"
- "Vehicle loses traction in desert with clear weather"
- "Red light violations in heavy rain"

## How it works

```mermaid
flowchart TD
    UI["Web UI<br/>Vite + React + TypeScript"] -->|"POST /api/query"| API["FastAPI<br/>validation and structured errors"]
    CLI["CLI<br/>video-query"] --> PIPE
    API --> PIPE["Query pipeline"]
    PIPE --> PARSER{"QueryParser"}
    PARSER -->|"QUERY_PARSER=bedrock"| BEDROCK["Claude on Amazon Bedrock"]
    PARSER -->|"QUERY_PARSER=stub"| STUB["Offline keyword parser"]
    BEDROCK --> VALIDATE["Filter schema validation"]
    STUB --> VALIDATE
    VALIDATE --> CORRECT["Domain corrections<br/>5 rules"]
    CORRECT --> FILTER["Filtering<br/>substring and color + type matching"]
    FILTER --> DATA[("Dataset<br/>sample TSV, local TSV or S3")]
```

1. **Parse.** Claude converts the query into a JSON metadata filter, guided by a prompt with traffic and collision domain rules and the dataset's own column values. Only allowlisted columns are sent: no driver names, GPS coordinates, timestamps or IDs.
2. **Correct.** Five rules fix the model's systematic mistakes: vehicle model aliasing ("Kenworth T680"), loss of traction mapped to the right field, traffic signal reclassification, negation handling, and moving a hit vehicle to `objects_hit`.
3. **Filter.** Substring and color + vehicle-type matching over the dataset, with street abbreviation handling ("Ave" and "Avenue").

| Search | Correction fired (amber) | Exclusion filter (rose) |
|---|---|---|
| ![Search screen with example queries](docs/screenshots/search.png) | ![Query pipeline with a correction fired, above the matching video](docs/screenshots/corrections.png) | ![Exclusion query with the excluded vehicles shown in rose](docs/screenshots/exclusion.png) |

## Quickstart (Windows PowerShell)

Needs Python 3.10+ and Node.js 20+. No AWS account is needed: by default the app runs on a synthetic sample with an offline parser.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

.\scripts\dev.ps1          # API on :8000 and UI on http://localhost:5173 (Ctrl+C stops both)
```

Run the checks:

```powershell
pytest                     # backend: 90 tests
.\scripts\check.ps1        # pytest + frontend type-check/build + lint
```

Other entry points: `video-query "Red light violations in heavy rain"` (CLI) and `video-query-api` (API only, docs at `/docs`).

## Using Claude on Bedrock

Copy `.env.example` to `.env` and set:

```ini
QUERY_PARSER=bedrock
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=us.anthropic.claude-opus-5-6          # any model your account can invoke
BEDROCK_FALLBACK_MODEL_ID=us.anthropic.claude-opus-4-8 # retried if the model declines; empty disables
DATA_PATH=C:/path/to/video_features.tsv                # or S3_BUCKET + S3_KEY
```

AWS credentials come from the standard AWS chain (environment variables, `AWS_PROFILE`, or `~/.aws/credentials`) and are never stored in the repo. All settings are listed in [.env.example](.env.example).

## API

| Method | Path | Returns |
|---|---|---|
| GET | `/api/health` | Status, active parser and model, dataset source and size |
| GET | `/api/examples` | Example queries for the UI |
| POST | `/api/query` | `{"query": "...", "limit": 50}` → parser output, corrections fired, applied filter, notes, matching rows |

Errors share one shape, `{"error": {"code": "...", "message": "..."}}`: 400 for a bad query, 422 for a malformed body, 502/503/504 when the model fails, is not configured, or times out. Rows never include driver names or GPS coordinates.

## Engineering hardening

The hackathon notebook was turned into a tested package. Six bugs were found and fixed along the way:

| | Bug | Fix |
|---|---|---|
| B1 | "Exclude silver vehicles" kept a "Silver Volkswagen Atlas SUV" (the README's own example) | Exclusions use the same color + type matcher as inclusions |
| B2 | A failed model call returned **every** row | Structured errors mapped to HTTP 502/503/504 |
| B3 | Replies in a markdown code fence skipped all corrections | Fences are stripped before parsing |
| B4 | Filters on unknown columns were dropped silently | Logged and returned as notes |
| B5 | Credentials read from non-standard, case-sensitive env names | Standard AWS credential chain |
| B6 | A filter step with zero matches dropped every column | Boolean masks keep the frame's shape |

Tests cover each fix, the HTTP API, and golden end-to-end cases (`backend/tests/golden/cases.json`) that pin the exact corrections and row IDs for the README queries.

## Repository layout

| Path | Contents |
|---|---|
| `backend/app/` | Python package: config, parsers, corrections, filtering, pipeline, CLI, FastAPI app |
| `backend/tests/` | Unit, API and golden tests |
| `frontend/` | Vite + React + TypeScript UI (plain CSS) |
| `data/sample_videos.tsv` | **Synthetic** 30-row sample, generated by `scripts/make_sample_data.py` |
| `scripts/` | `dev.ps1` (run everything), `check.ps1` (all checks) |
| `notebooks/exploration.ipynb` | The original hackathon notebook, kept for reference |

## Known limitations

- **Synthetic data only.** The hackathon dataset is private and not included. The 30-row sample matches its columns but not its distribution, so results here say nothing about accuracy.
- **Bedrock path not tested live.** It is tested against a fake client covering success, fenced replies, refusals, timeouts and credential errors, but has not been run against AWS since the refactor.
- **Prompt changed since the hackathon.** Private columns are no longer shown to the model, and the query is wrapped in delimiter tags. This may move the 83.2/90 score slightly; it has not been re-measured.
- **The offline parser is a keyword heuristic**, for demos and tests. It does not approximate Claude's accuracy.
- **Local demo, not a deployment.** The API has no authentication or rate limiting.

## Key insights from the hackathon

1. Prompt engineering beat embeddings for this task.
2. Post-processing was critical: Claude alone scored ~75/90; corrections brought it to 83.2/90.
3. Domain knowledge mattered: traffic and collision terminology was crucial.

## What's next

- Re-score on the real test set with current Claude models
- Measure how much each correction rule contributes
- Add vector embeddings for semantic matching of free-text fields

---

Built for the MotiveVerse AI Hackathon 2025. Case study: [CASE_STUDY.md](CASE_STUDY.md).
