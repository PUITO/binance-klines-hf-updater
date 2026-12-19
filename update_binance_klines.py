#!/usr/bin/env python3
"""
Daily updater for Binance Spot klines (3m, 5m, 15m, 30m) from data-api.binance.vision
to Hugging Face dataset. Data stored by year in optimized Parquet (zstd, float32).

Note: Binance has no native 10m klines; 15m is used instead of 10m.
"""
import os
import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional
import requests
import pandas as pd
from huggingface_hub import HfApi, create_repo, hf_hub_download, upload_file

HF_TOKEN = os.getenv("HF_TOKEN")
if not HF_TOKEN:
    raise ValueError("HF_TOKEN environment variable is required")

HF_REPO_ID = "puito123/binance-klines-multi-tf"
INTERVALS = ["3m", "5m", "15m", "30m"]
SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT",
    "MATICUSDT", "LTCUSDT", "BCHUSDT", "UNIUSDT", "ATOMUSDT",
    "ETCUSDT", "XLMUSDT", "TRXUSDT", "NEARUSDT", "APTUSDT"
]
LIMIT = 1000
BASE_URL = "https://data-api.binance.vision/api/v3/klines"
OUTPUT_DIR = "dataset"

COLS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"
]

def fetch_klines(symbol: str, interval: str, start_time: Optional[int] = None) -> List[List]:
    """Fetch up to LIMIT recent or from start_time klines."""
    params = {"symbol": symbol, "interval": interval, "limit": LIMIT}
    if start_time:
        params["startTime"] = start_time
    resp = requests.get(BASE_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()

def klines_to_df(klines: List[List], symbol: str, interval: str) -> pd.DataFrame:
    if not klines:
        return pd.DataFrame()
    df = pd.DataFrame(klines, columns=COLS)
    num_cols = ["open", "high", "low", "close", "volume", "quote_volume", "taker_buy_base", "taker_buy_quote"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float32")
    df["open_time"] = pd.to_numeric(df["open_time"]).astype("int64")
    df["close_time"] = pd.to_numeric(df["close_time"]).astype("int64")
    df["trades"] = pd.to_numeric(df["trades"]).astype("int32")
    df["symbol"] = symbol
    df["interval"] = interval
    df["date"] = pd.to_datetime(df["open_time"], unit="ms", utc=True).dt.date.astype(str)
    return df.drop(columns=["ignore"])

def load_existing(year: int, symbol: str, interval: str) -> pd.DataFrame:
    """Download existing yearly parquet from HF if present."""
    filename = f"{year}/{interval}/{symbol}.parquet"
    try:
        path = hf_hub_download(
            repo_id=HF_REPO_ID,
            filename=filename,
            repo_type="dataset",
            token=HF_TOKEN,
        )
        return pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()

def save_and_upload(df: pd.DataFrame, year: int, symbol: str, interval: str):
    if df.empty:
        return
    os.makedirs(f"{OUTPUT_DIR}/{year}/{interval}", exist_ok=True)
    local_path = f"{OUTPUT_DIR}/{year}/{interval}/{symbol}.parquet"
    df.to_parquet(local_path, compression="zstd", index=False)
    remote_path = f"{year}/{interval}/{symbol}.parquet"
    upload_file(
        path_or_fileobj=local_path,
        path_in_repo=remote_path,
        repo_id=HF_REPO_ID,
        repo_type="dataset",
        token=HF_TOKEN,
        commit_message=f"Update {year}/{interval}/{symbol} {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
    )
    print(f"Uploaded {remote_path} ({len(df)} rows)")

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    try:
        create_repo(HF_REPO_ID, repo_type="dataset", token=HF_TOKEN, private=True, exist_ok=True)
        print(f"Repo {HF_REPO_ID} ready.")
    except Exception as e:
        print("Repo create/check:", e)

    # Fetch recent data (last ~2 days worth to cover gaps)
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    lookback_ms = 2 * 24 * 60 * 60 * 1000  # 2 days
    start_ms = now_ms - lookback_ms

    for interval in INTERVALS:
        for symbol in SYMBOLS:
            print(f"Processing {symbol} {interval}...")
            try:
                data = fetch_klines(symbol, interval, start_time=start_ms)
                new_df = klines_to_df(data, symbol, interval)
                if new_df.empty:
                    print(f"  No new data for {symbol} {interval}")
                    continue

                # Group by year and merge with existing
                new_df["year"] = pd.to_datetime(new_df["open_time"], unit="ms", utc=True).dt.year
                for year, year_df in new_df.groupby("year"):
                    existing = load_existing(year, symbol, interval)
                    if not existing.empty:
                        combined = pd.concat([existing, year_df], ignore_index=True)
                        combined = combined.drop_duplicates(subset=["open_time"], keep="last")
                        combined = combined.sort_values("open_time").reset_index(drop=True)
                    else:
                        combined = year_df.sort_values("open_time").reset_index(drop=True)
                    save_and_upload(combined, year, symbol, interval)
                time.sleep(0.2)  # rate limit courtesy
            except Exception as e:
                print(f"Error {symbol} {interval}: {e}")

    print("Daily update complete.")

if __name__ == "__main__":
    main()
