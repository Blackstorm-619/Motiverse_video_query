# Data

`sample_videos.tsv` is **synthetic**. Every row was invented by `scripts/make_sample_data.py`. It uses the same columns as the hackathon's `video_features.tsv` so the pipeline, tests and demo run offline. Driver names (`Synthetic Driver NN`) and camera IDs (`91000000NN`) are placeholders.

The real hackathon dataset is private and must not be committed. `.gitignore` ignores everything in this folder except this README and the sample. To use a real dataset, set `DATA_PATH` (local `.tsv`/`.csv`) or `S3_BUCKET` + `S3_KEY`.

To regenerate the sample:

```powershell
python scripts/make_sample_data.py
```
