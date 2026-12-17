# Test Suite: Shipwreck Data Pipeline

## Overview

This test suite validates the data pipeline components:
1. **SPARQL Query Execution** - Query syntax and execution against Wikidata
2. **Schema Transformation** - Mapping Wikidata → Wreckship schema
3. **Deduplication Accuracy** - Spatial + fuzzy name matching
4. **Schema Compliance** - Output validation against Wreckship schema

---

## Running the Tests

```bash
cd "/Users/eshtiaqahmad/ship wrech "
python -m pytest tests/pipeline_tests.py -v
```

Or run individual test files:

```bash
python tests/test_schema_mapper.py
python tests/test_deduplication.py
python tests/test_sparql_query.py
python tests/test_schema_compliance.py
```