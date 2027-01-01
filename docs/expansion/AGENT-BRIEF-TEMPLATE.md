# Agent brief template

Read this file, then only the docs and files your role owns. Do not re-audit the repo.

## Identity

- Programme branch: `expansion/integration`
- Your branch: `expansion/<team>-<role>` from `OWNERSHIP.md`. PR into `expansion/<team>`. Shared roles use `expansion/shared/<role>` into `expansion/integration`. Do not create `expansion/shared`.
- Canonical site: `https://www.wreckship.me`
- Catalogue: 20,938 records. SHA-256 `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd`

## Owner orchestration rules

1. Follow the roadmap and wave order in `OWNERSHIP.md`.
2. Stay inside your workstream.
3. Do only your assigned role.
4. Edit only files you own.
5. Respect dependencies. Stub against published contracts if an input is not merged yet.
6. Work in parallel with other roles on your team. Do not edit their files.
7. Send architecture conflicts to your lead, then Integration. Do not redesign the site.
8. Expect independent review and QA. Do not mark your own work verified.
9. Hand finished work to your lead. Only Integration merges into `expansion/integration`.
10. Report in the format below. Do not write a second progress system.

## Constraints

- $0. No paid APIs, maps, DBs, analytics, search, or hosting.
- No framework migration. Preserve URLs, shards, wreck pages, Functions, search, SEO, CSP, build, deploy.
- `dist/` must stay strictly under 18,000 files. Do not add thousands of HTML pages.
- Unknown stays unknown. Missing casualties are not zero. Recorded ranges are known; `deaths=range` selects the 8 range rows. Recorded text figures stay verbatim; `deaths=text` selects those 5 rows.
- Do not invent country, cause, conflict, coordinates, or dates.
- Do not touch the enrichment pipeline, its caches, or `data/enrichments/*`.
- Do not deploy. Do not merge or push `main`. No `git reset --hard`, `git clean`, or catalogue rewrites.
- Keep each feature on 1–3 routes.
- Do not touch `globe/**`, globe data files, or shared globe scripts without explicit owner approval.
- Ignore the pre-existing Vercel `Deployment was blocked` check. Never start a run just to comment on it.

## Token discipline

- Read: this brief, `OWNERSHIP.md` (your row + contracts), your feature section in `FEATURE-SPECS.md`, and files you own.
- Read `DATA-AUDIT.md` only if you compute, filter, or test catalogue facts.
- Read `SHARED-INFRA.md` only if you are shared foundation, a lead, or Integration.
- Do not re-count the catalogue, rebuild the architecture map, or re-read `CLAUDE.md` history.
- Do not open unrelated wreck pages, enrichment docs, or the whole `dist/` tree.
- Keep reports under 15 lines.

## Reporting format

```
Role:
Branch:
Commit:
Files changed:
Contracts used:
Tests run + results:
Known limitations:
Handoff to lead:
```

Team leads add: specialist branches merged, page wired, remaining blockers.
QA/Review add: defects with file, severity, and owning role. Do not patch product code.
