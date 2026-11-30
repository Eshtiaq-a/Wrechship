# Incoming incident drops

Drop CSV or JSON files here, then run:

```bash
python3 scripts/ingest_incidents.py from-incoming --dry-run
python3 scripts/ingest_incidents.py from-incoming
```

CSV headers (case-insensitive): `name`, `date`, `lat`, `lon`, `cls`, `deaths`, `sea`, `precision`, `desc`, `src`

See `samples/incidents.example.csv` for a template.
