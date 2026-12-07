# Binance Klines Multi-Timeframe HF Updater

Daily automatic fetcher of Binance Spot klines (3m, 5m, 15m, 30m) from `https://data-api.binance.vision` and upload to Hugging Face dataset.

## Dataset

Private dataset: [puito123/binance-klines-multi-tf](https://huggingface.co/datasets/puito123/binance-klines-multi-tf)

Storage: Optimized Parquet with zstd compression, float32 prices/volumes, partitioned by interval/symbol + combined file.

## Setup for Daily Automation

1. In this GitHub repo, go to **Settings > Secrets and variables > Actions**.
2. Add a new repository secret named `HF_TOKEN` with your Hugging Face access token (write permission).
3. The workflow `.github/workflows/daily-update.yml` runs daily at 01:00 UTC, or you can trigger manually via Actions tab.

## Manual Run

```bash
export HF_TOKEN=your_token
pip install -r requirements.txt
python update_binance_klines.py
```

## Notes

- Binance does not support native 10m klines; 15m is used instead.
- Currently tracks top 20 USDT pairs. Edit `SYMBOLS` list in the script to expand.
- Respects rate limits with small delays.
- Dataset is private by default.
