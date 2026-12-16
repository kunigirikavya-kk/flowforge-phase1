import json
from pathlib import Path
from typing import Iterable

import httpx
import pandas as pd


def extract_csv(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(Path(path))

def extract_excel(path: str | Path, sheet_name: str | int = 0) -> pd.DataFrame:
    return pd.read_excel(Path(path), sheet_name=sheet_name)

def extract_json(path: str | Path) -> pd.DataFrame:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return pd.DataFrame(data)
    if isinstance(data, dict):
        return pd.json_normalize(data)
    raise ValueError("JSON must contain an object or list")

async def extract_rest_api(url: str, timeout: float = 15.0) -> pd.DataFrame:
    if not url.startswith(("https://", "http://")):
        raise ValueError("REST API URL must use HTTP or HTTPS")
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
    if isinstance(data, list):
        return pd.DataFrame(data)
    if isinstance(data, dict):
        for key in ("data", "items", "results"):
            if isinstance(data.get(key), list):
                return pd.DataFrame(data[key])
        return pd.json_normalize(data)
    raise ValueError("API response must contain a JSON object or array")

def clean_and_normalize(
    frame: pd.DataFrame,
    columns: Iterable[str] | None = None,
) -> pd.DataFrame:
    result = frame.copy()
    if columns:
        missing = [column for column in columns if column not in result.columns]
        if missing:
            raise ValueError("Missing required columns: " + ", ".join(missing))
    for column in result.select_dtypes(include=["object"]).columns:
        result[column] = result[column].apply(
            lambda value: value.strip() if isinstance(value, str) else value
        )
    result = result.drop_duplicates()
    result = result.dropna(how="all")
    return result

def batch_process(frame: pd.DataFrame, batch_size: int = 1000):
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    for start in range(0, len(frame), batch_size):
        yield frame.iloc[start:start + batch_size].copy()

def export_csv(frame: pd.DataFrame, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(destination, index=False)
    return destination

def export_excel(frame: pd.DataFrame, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    frame.to_excel(destination, index=False)
    return destination
