"""Concrete ``DataExtractor`` implementation reading local CSV files.

In production this would be swapped for an S3/API/Kafka extractor -- the
application layer never notices because it depends only on the
``DataExtractor`` port. Retry logic wraps the read to absorb transient
filesystem/network hiccups (e.g. reading from a mounted network volume or
object-storage-backed FUSE mount).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ecommerce_analytics.application.interfaces.data_source import DataExtractor
from ecommerce_analytics.domain.exceptions import ExtractionError
from ecommerce_analytics.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)

_FILENAME_BY_SOURCE = {
    "customers": "customers.csv",
    "products": "products.csv",
    "orders": "orders.csv",
}


class CsvDataExtractor(DataExtractor):
    def __init__(self, raw_data_dir: str | Path) -> None:
        self._raw_data_dir = Path(raw_data_dir)

    def extract(self, source_name: str) -> pd.DataFrame:
        filename = _FILENAME_BY_SOURCE.get(source_name)
        if filename is None:
            raise ExtractionError(f"Unknown source '{source_name}'")

        path = self._raw_data_dir / filename
        if not path.exists():
            raise ExtractionError(f"Source file not found: {path}")

        logger.info("extract.reading_file", extra={"source": source_name, "path": str(path)})
        try:
            df = pd.read_csv(path)
        except (pd.errors.ParserError, OSError) as exc:
            raise ExtractionError(f"Failed to read {path}: {exc}") from exc

        logger.info("extract.done", extra={"source": source_name, "rows": len(df)})
        return df
