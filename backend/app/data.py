"""Load the video-features dataset from a local file, S3, or the bundled synthetic sample."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import SAMPLE_DATA_PATH, Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Dataset:
    """A loaded dataset and a human-readable description of where it came from."""

    df: pd.DataFrame
    source: str


def _separator_for(name: str) -> str:
    return "," if name.lower().endswith(".csv") else "\t"


def _read_local(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")
    return pd.read_csv(path, sep=_separator_for(path.name))


def _read_s3(bucket: str, key: str, region: str) -> pd.DataFrame:
    import boto3  # imported lazily so offline use never needs AWS

    s3 = boto3.client("s3", region_name=region)
    obj = s3.get_object(Bucket=bucket, Key=key)
    return pd.read_csv(io.BytesIO(obj["Body"].read()), sep=_separator_for(key))


def load_dataset(settings: Settings) -> Dataset:
    """Load the dataset named by ``settings``.

    Precedence: ``DATA_PATH``, then ``S3_BUCKET`` + ``S3_KEY``, then the synthetic sample.
    """
    if settings.data_path is not None:
        df = _read_local(settings.data_path)
        source = f"file:{settings.data_path}"
    elif settings.s3_bucket and settings.s3_key:
        df = _read_s3(settings.s3_bucket, settings.s3_key, settings.aws_region)
        source = f"s3://{settings.s3_bucket}/{settings.s3_key}"
    else:
        df = _read_local(SAMPLE_DATA_PATH)
        source = "synthetic sample (data/sample_videos.tsv)"
    logger.info("Loaded %d rows from %s", len(df), source)
    return Dataset(df=df, source=source)
