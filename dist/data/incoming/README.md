# Incoming incident drops

Optional manual feed for the automatic pipeline.

Drop CSV or JSON files here. The daily `auto` job (and `python3 scripts/ingest_incidents.py auto`) will merge them with Wikipedia / Wikidata discoveries.

```bash
python3 scripts/ingest_incidents.py from-incoming --dry-run
python3 scripts/ingest_incidents.py auto --dry-run
```

CSV headers (case-insensitive): `name`, `date`, `lat`, `lon`, `cls`, `deaths`, `sea`, `precision`, `desc`, `src`

See `samples/incidents.example.csv` for a template.
