# MotiveVerse AI Hackathon - Video Query System

**2nd Place | Score: 83.2/90**

## Problem Statement

Parse natural language queries to retrieve dashcam videos from a 500-video dataset with pre-extracted features.

### Example Queries

- "Show t-bone collisions but exclude silver vehicles"
- "Vehicle loses traction in desert with clear weather"
- "Red light violations in heavy rain"

## Solution Overview

**Architecture:** Claude LLM (AWS Bedrock) + Domain-Specific Post-Processing

### 1. Query Parsing (Claude)

- Convert natural language to structured metadata filters
- System prompt with traffic/collision domain rules
- Handles negation, vehicle descriptions, weather conditions

### 2. Error Correction (Post-Processing)

- Vehicle model aliasing: "Kenworth T680" matching
- Traffic signal reclassification
- Negation handling for exclusion filters
- Vehicle control disambiguation

### 3. Semantic Filtering

- Substring + semantic matching on dataset
- Support for color + vehicle type matching
- Abbreviation handling (Ave to Avenue)

## Performance

- **Score:** 83.2/90 on hidden test set
- **Dataset:** 500 dashcam videos with metadata
- **Accuracy:** 92.6% on test queries

## Tech Stack

- Claude on AWS Bedrock (the hackathon submission used Claude 3.5 Sonnet; the model is now configurable)
- Python 3.10+
- pandas, boto3, Anthropic Python SDK (Bedrock client), pydantic-settings

## Repository Layout

| Path | Contents |
|---|---|
| `backend/app/` | The query pipeline as a Python package (parser, corrections, filtering, CLI and HTTP API) |
| `frontend/` | Vite + React + TypeScript UI (plain CSS) |
| `scripts/` | `dev.ps1` (run backend + UI), `make_sample_data.py` |
| `data/sample_videos.tsv` | **Synthetic** sample dataset (30 rows) so everything runs offline |
| `notebooks/exploration.ipynb` | The original hackathon notebook, kept for reference |

The real hackathon dataset is private and is **not** in this repository. Point `DATA_PATH` (local TSV) or `S3_BUCKET`/`S3_KEY` at your own copy.

## How to Run (Windows PowerShell)

```powershell
# 1. Create a virtual environment and install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 2. Run a query offline (synthetic data + stub parser, no AWS needed)
video-query "Show t-bone collisions but exclude silver vehicles"
```

### Web UI

Requires Node.js 20+. Starts the API and the Vite dev server together (Ctrl+C stops both):

```powershell
.\scripts\dev.ps1          # UI at http://localhost:5173
```

The UI shows each query's path through the system: parser output, corrections that fired, and the filter that was applied, beside the matching videos.

### HTTP API

```powershell
video-query-api            # http://127.0.0.1:8000, interactive docs at /docs
```

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Status, active parser and model, dataset source and size |
| GET | `/api/examples` | Example queries for the UI |
| POST | `/api/query` | `{"query": "...", "limit": 50}` → raw filter, corrections applied, final filter, notes, matching rows |

Errors use one shape, `{"error": {"code": "...", "message": "..."}}`, with HTTP status 400 for a bad query, 422 for a malformed body, and 502/503/504 when the language model fails, is not configured, or times out. Rows never include driver names or GPS coordinates.

### Claude on Bedrock

To use Claude on Bedrock with your own data, copy `.env.example` to `.env` and set:

```powershell
QUERY_PARSER=bedrock
AWS_REGION=us-east-1
DATA_PATH=C:/path/to/video_features.tsv   # or S3_BUCKET / S3_KEY
```

AWS credentials come from the standard AWS chain (`AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`, `AWS_PROFILE`, or `~/.aws/credentials`). They are never read from code or committed.

On macOS/Linux, activate with `source .venv/bin/activate` instead.

## Key Insights

1. Prompt engineering > embeddings for this task
2. Post-processing critical — Claude alone scored ~75%, corrections brought it to 83.2%
3. Domain knowledge matters — traffic/collision terminology was crucial

## What's Next

- Add vector embeddings for semantic search
- Quantify correction logic effectiveness
- Test on larger query sets

---

Built for MotiveVerse AI Hackathon 2025
