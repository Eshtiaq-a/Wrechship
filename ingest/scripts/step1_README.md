# 📊 Step 1: Every Lost Ship CSV Bulk Downloader

**Status**: ✅ Ready to run | **Cost**: $0 | **Time**: 5-15 minutes

## What This Does

Downloads bulk CSV.gz files from EveryLostShip.com (340,000+ shipwreck records) and extracts them for processing.

## Source Datasets Available

| Dataset | URL Pattern | Estimated Records | Region |
|---------|-------------|-------------------|--------|
| global | `/downloads/global.csv.gz` | ~150,000 | Worldwide |
| shom | `/downloads/shom-france.csv.gz` | ~40,000 | French waters |
| ireland | `/downloads/ireland.csv.gz` | ~25,000 | Irish wrecks |
| nova_scotia | `/downloads/nova-scotia.csv.gz` | ~15,000 | Canadian East Coast |
| cuba | `/downloads/cuba.csv.gz` | ~20,000 | Caribbean |
| gulf_of_mexico | `/downloads/gulf-of-mexico.csv.gz` | ~35,000 | North American Gulf |

**Total**: ~340,000 records (per their documentation)

## Output

- `data/raw/*.csv.gz` - Downloaded compressed files
- `data/processed/wrecks_raw_YYYYMMDD.parquet` - Flattened records
- `data/processed/download_metadata.json` - Download stats

## Next Steps

1. **Run this pipeline**: `python ingest/scripts/step1_everylostship_download.py`
2. **Verify output**: Check total record count
3. **Proceed to Step 2**: Schema mapping + deduplication

## Running It (Free)

```bash
# Install dependencies (free)
pip install pandas requests tqdm

# Run the pipeline
python ingest/scripts/step1_everylostship_download.py
```

## Verification Checklist

- [ ] Downloads complete without errors
- [ ] At least 100,000 records extracted (should be ~340K)
- [ ] Parquet file created
- [ ] Metadata JSON shows successful download

---

## Run Status

**Run this now to start the pipeline.** I'll check back for the output and proceed to Step 2 (schema mapping, deduplication, AIS enrichment).