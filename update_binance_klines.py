#!/usr/bin/env python3
"""
Daily updater for Binance klines (3m, 5m, 15m, 30m) from data-api.binance.vision
to a Hugging Face dataset. Optimized Parquet storage with zstd compression.
Note: 10m is not a native Binance interval; using 15m instead.
"""
import os
import time
from datetime import datetime, timezone
from typing import List
import requests
import pandas as pd
from huggingface_hub import HfApi, create_repo, upload_folder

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

def fetch_klines(symbol: str, interval: str) -> List[List]:
    params = {"symbol": symbol, "interval": interval, "limit": LIMIT}
    resp = requests.get(BASE_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()

def klines_to_df(klines: List[List], symbol: str, interval: str) -> pd.DataFrame:
    cols = [
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"
    ]
    df = pd.DataFrame(klines, columns=cols)
    for c in ["open", "high", "low", "close", "volume", "quote_volume", "taker_buy_base", "taker_buy_quote"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float32")
    df["open_time"] = pd.to_numeric(df["open_time"]).astype("int64")
    df["close_time"] = pd.to_numeric(df["close_time"]).astype("int64")
    df["trades"] = pd.to_numeric(df["trades"]).astype("int32")
    df["symbol"] = symbol
    df["interval"] = interval
    df["date"] = pd.to_datetime(df["open_time"], unit="ms", utc=True).dt.date.astype(str)
    return df.drop(columns=["ignore"])

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    try:
        create_repo(HF_REPO_ID, repo_type="dataset", token=HF_TOKEN, private=True, exist_ok=True)
        print(f"Repo {HF_REPO_ID} ready.")
    except Exception as e:
        print("Repo create/check:", e)

    all_dfs = []
    for interval in INTERVALS:
        for symbol in SYMBOLS:
            print(f"Fetching {symbol} {interval}...")
            try:
                data = fetch_klines(symbol, interval)
                if data:
                    df = klines_to_df(data, symbol, interval)
                    all_dfs.append(df)
                    path = f"{OUTPUT_DIR}/{interval}/{symbol}.parquet"
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    df.to_parquet(path, compression="zstd", index=False)
                time.sleep(0.15)
            except Exception as e:
                print(f"Error {symbol} {interval}: {e}")

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        combined.to_parquet(f"{OUTPUT_DIR}/combined_recent.parquet", compression="zstd", index=False)
        print(f"Total rows: {len(combined)}")

        upload_folder(
            repo_id=HF_REPO_ID,
            folder_path=OUTPUT_DIR,
            repo_type="dataset",
            token=HF_TOKEN,
            commit_message=f"Daily update {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC"
        )
        print("Uploaded to Hugging Face.")
    else:
        print("No data fetched.")

if __name__ == "__main__":
    main()
