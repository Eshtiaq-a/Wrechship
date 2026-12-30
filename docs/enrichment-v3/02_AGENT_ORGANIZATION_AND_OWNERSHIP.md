# 02 — Permanent Multi-Agent Organization & Ownership Matrix

## 1. Organizational Hierarchy

```
Project Owner
     │
     ▼
O0 — Chief Orchestrator
     ├── A1 — Maritime Research Agent          (scripts/enrichment_v3/research_agent.py)
     ├── A2 — Source Retrieval Agent           (scripts/enrichment_v3/source_retrieval.py)
     ├── A3 — Vessel Identity Agent            (scripts/enrichment_v3/vessel_identity.py)
     ├── A4 — Geographic Intelligence Agent    (scripts/enrichment_v3/geo_intelligence.py)
     ├── A5 — Historical Verification Agent    (scripts/enrichment_v3/historical_verification.py)
     ├── A6 — Independent Evidence Auditor     (scripts/enrichment_v3/evidence_auditor.py)
     ├── A7 — Quality Architecture Engineer    (scripts/enrichment_v3/decision_engine.py + contracts.py)
     ├── A8 — Integration Engineer             (scripts/enrichment_v3/pipeline.py + migration.py)
     ├── A9 — Adversarial Testing Agent        (tests/test_enrichment_v3_adversarial.py + tests/test_enrichment_v3_pipeline.py)
     └── A10 — Performance & Cost Engineer     (scripts/enrichment_v3/cache_and_limits.py)
```

---

## 2. Role Boundaries & Exclusive File Ownership

| Role | Primary Module(s) | Core Responsibilities | Hard Boundaries |
|---|---|---|---|
| **O0 — Chief Orchestrator** | `docs/enrichment-v3/*`, `scripts/enrichment_v3/__init__.py` | Owns architecture, task dependencies, conflict resolution, roadmap, and independent audit sign-off. | Never accepts unsupported claims; never merges/deploys without owner approval; never certifies own code without independent audit. |
| **A1 — Maritime Research Agent** | `scripts/enrichment_v3/research_agent.py` | Generates per-incident research plans, runs up to 3 bounded search iterations (alias expansion, historical prefixes, year+vessel queries), extracts grounded factual claims. | Must strictly distinguish retrieved evidence from hypotheses; stops on exhaustion criteria. |
| **A2 — Source Retrieval Agent** | `scripts/enrichment_v3/source_retrieval.py` | Fetches original pages (Wikipedia REST/API, Wikidata EntityData, existing catalogue URLs), classifies source tiers (1–4), extracts passages, detects dead URLs & circular/mirror citations. | Never fabricates source text; never marks a failed HTTP request as verified. |
| **A3 — Vessel Identity Agent** | `scripts/enrichment_v3/vessel_identity.py` | Resolves vessel prefixes (`RMS/SS/HMS/MV/USS/SMS/U-`), historical spellings, homonyms, and incident-vs-vessel collisions. | Never merges distinct vessels or different incidents of the same vessel. |
| **A4 — Geographic Intelligence Agent** | `scripts/enrichment_v3/geo_intelligence.py` | Validates existing coordinates, extracts Wikidata `P625`, geocodes documented locations via free Nominatim/OSM, assigns honest precision tiers (`EXACT_WRECK_SITE` -> `UNKNOWN`). | Rejects fabricated/impossible coordinates; never requires exact coordinates to PASS. |
| **A5 — Historical Verification Agent** | `scripts/enrichment_v3/historical_verification.py` | Reconciles date precision (`1912` vs `1912-04-15`), casualty ranges (`1500` vs `1517`), and vessel class ontology (`ocean liner` vs `ferry`). | Separates precision differences from genuine material contradictions. |
| **A6 — Independent Evidence Auditor** | `scripts/enrichment_v3/evidence_auditor.py` | Independently audits every citation URL, passage grounding, source tier, circularity, identity match, and fabrication risk. | Must not echo A1's conclusions; challenges weak identity or Tier-4-only claims. |
| **A7 — Quality Architecture Engineer** | `scripts/enrichment_v3/contracts.py`, `scripts/enrichment_v3/decision_engine.py` | Owns the single authoritative binary `PASS / FAIL` decision contract and engine. | Zero `QUARANTINE`, zero `human_approval_required`, zero optional-field gates. |
| **A8 — Integration Engineer** | `scripts/enrichment_v3/pipeline.py`, `scripts/enrichment_v3/migration.py` | Connects A1–A10 into production execution, resumable batch runs, and auditable migration/rollback into `data/incidents.js`. | Never silently overwrites `data/incidents.js`; preserves before/after provenance. |
| **A9 — Adversarial Testing Agent** | `tests/test_enrichment_v3_pipeline.py`, `tests/test_enrichment_v3_adversarial.py` | Tests famous wrecks, obscure wrecks, missing coords, casualty conflicts, date precision, duplicates, fabricated citations, zero-source records, and adversarial PASS-forging attacks. | Never weakens assertions to achieve green tests. |
| **A10 — Performance & Cost Engineer** | `scripts/enrichment_v3/cache_and_limits.py` | Disk cache, polite per-host rate limits, atomic checkpoints, resumability, concurrency bounds, LLM token & latency accounting. | Enforces `$0` budget and minimizes redundant LLM/HTTP calls. |

---

## 3. Coordination & Conflict-Resolution Rules

1. **No concurrent conflicting writes**: Only the designated owner modifies a module in a given commit.
2. **Evidence beats hypothesis**: If `A6` (Evidence Auditor) challenges a claim from `A1` (Research Agent), `A1` must either retrieve stronger Tier 1–3 evidence in the next iteration or drop the ungrounded claim before `A7` (Decision Engine) evaluates the record.
3. **Single decision authority**: Only `A7` (`decision_engine.py`) emits `PASS` or `FAIL`. All upstream agents emit structured domain statuses (`research_status`, `identity_status`, `evidence_status`, `verification_status`).
4. **Independent sign-off**: Before `O0` marks any phase complete, an independent auditor agent reviews the implementation, tests, security, and data integrity.
