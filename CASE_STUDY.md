# Dashcam Video Query

Natural-language search over dashcam video metadata. 2nd place, MotiveVerse AI Hackathon 2025.

## Problem

Find the right clips among 500 dashcam videos using plain-English queries like "show t-bone collisions but exclude silver vehicles". Keyword search can't handle negation, vehicle descriptions or traffic terminology.

## Architecture & Stack

Claude on Amazon Bedrock turns each query into a JSON metadata filter. Five domain rules correct its systematic mistakes, and a pandas engine matches rows. FastAPI serves the pipeline. A Vite + React + TypeScript UI shows every step, from parser output to applied filter. An offline parser and a synthetic dataset let it run without AWS.

## Hardest Technical Challenge

Making LLM output trustworthy. The model put vehicle models, loss of traction and traffic signals in the wrong fields, and a failed call silently returned every row. The answer was layered: correction rules, schema validation, and structured errors mapped to HTTP status codes.

## Result / Metrics

- 83.2/90 on the hidden test set (2nd place). Claude alone scored ~75/90; post-processing produced the jump.
- Refactor: fixed six bugs (B1–B6), including an exclusion bug in the project's own README example, and added 90 tests.

## Next Improvements

Re-score with current Claude models, measure each rule's contribution, and add embeddings for free-text fields.
