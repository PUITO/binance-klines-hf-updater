# Binance Klines Multi-Timeframe HF Updater

Daily automatic fetcher of Binance Spot klines (**3m, 5m, 15m, 30m**) from `https://data-api.binance.vision/api/v3/klines` and upload to a private Hugging Face dataset.

## Dataset

Private dataset: [puito123/binance-klines-multi-tf](https://huggingface.co/datasets/puito123/binance-klines-multi-tf)

### Storage structure (optimized)
- Yearly partitioned: `YYYY/INTERVAL/SYMBOL.parquet`
- Parquet with **zstd** compression
- float32 for prices/volumes, int64 timestamps
- Deduplicated on `open_time`

Example:
```
2025/3m/BTCUSDT.parquet
2025/5m/ETHUSDT.parquet
2026/15m/BTCUSDT.parquet
...
```

## Setup for Daily Automation

1. In this GitHub repo → **Settings → Secrets and variables → Actions**
2. Add repository secret named `HF_TOKEN` = your Hugging Face access token (needs write access to the dataset)
3. Workflow runs daily at **01:00 UTC**, or trigger manually from the Actions tab

## Manual Run

```bash
export HF_TOKEN=hf_your_token_here
pip install -r requirements.txt
python update_binance_klines.py
```

## Notes

- **10m interval**: Binance does not support native 10m klines. Using 15m instead. (Supported: 1m, 3m, 5m, 15m, 30m, ...)
- Currently tracks top 20 USDT pairs. Edit `SYMBOLS` list in the script to add more.
- Incremental: each run fetches ~2 days of recent data, merges with existing yearly files, removes duplicates.
- Respects rate limits with small delays.
- Dataset is private by default.
- For full historical backfill of past years, you can extend the script or use bulk downloads from data.binance.vision then convert to the same Parquet format and upload.
