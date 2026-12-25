# PHASE2K_GIT_INTEGRATION_K16

Phase: 2K | Role: K16 — Git and Integration Auditor | Date: 2026-12-24
Repository: `/Users/eshtiaqahmad/ship wrech ` (note trailing space)
Remote: `https://github.com/Eshtiaq-a/Wrechship.git`
Mode: Read-only git inspection (zero git mutations executed)

---

## Executive Summary

- **True current `main` hash:** `a3d075c1de4707b6ea4cdf1ea56f892805fc23d3` (`a3d075c1`) — 1 commit ahead of the Phase 2K directive's assumed `60018695` (`60018695217392e0a1bd7f8bbf8fbd94e1841887`). Local `main`, `HEAD`, `origin/main`, and `origin/HEAD` all match `a3d075c1`.
- **Branch inventory:** 2 local branches (`main`, `phase2/security-and-ai-readiness`) and 34 remote branch heads on `origin` (1 `main`, 7 `cursor/*`, 23 `chore/auto-wrecks-*`, 3 `chore/wikidata-ingest-*`) plus 4 `refs/pull/{1..4}/head` refs.
- **Namespace discrepancy:** The Phase 2K directive and `PHASE2J_GIT_INTEGRATION_MAP.md` refer to `cursor/auto-wrecks-*` and `cursor/wikidata-ingest-*`, but the actual remote branches are `origin/chore/auto-wrecks-*` (23 branches) and `origin/chore/wikidata-ingest-*` (3 branches). Additionally, `cursor/phase2h-*` refs listed in the Phase 2J map no longer exist locally or on `origin`.
- **Catalogue-mutating branches:** Exactly **26 remote branches** (all 23 `origin/chore/auto-wrecks-*` and all 3 `origin/chore/wikidata-ingest-*`) modify `data/incidents.js` (plus `data/ingest_state.json` and, for `auto-wrecks-*`, `data/geocode_cache.json`). From `20261218-111946` onward they also reformat `data/incidents.js` from 287,174 lines to ~21k lines (`287,171` deletions). None of the 7 `origin/cursor/*` branches or `phase2/security-and-ai-readiness` have unmerged changes relative to `main`.
- **Working-tree state:** Tracked file `tests/slug_name_map.json` is currently **modified** (`M`), and untracked files exist under `data/enrichments/phase2k/` and `docs/wreckship-improvement/phase2k/`. `data/incidents.js` is clean and matches baseline SHA-256 `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`.

---

## Risk & Defect Register (`K16-GI-*`)

| ID | Severity | Finding |
|---|---|---|
| `K16-GI-01` | **MEDIUM** | **Stale Phase 2K base hash in directive (`60018695` vs `a3d075c1`)**: The directive assumed `60018695`, whereas `main` and `origin/main` are at `a3d075c1` (+1 commit updating Phase 2J report hashes). Branching from `60018695` would cause immediate divergence from `main`. |
| `K16-GI-02` | **HIGH** | **26 unmerged `origin/chore/*` branches mutate protected `data/incidents.js` & reformat 287k lines**: All 23 `origin/chore/auto-wrecks-*` and 3 `origin/chore/wikidata-ingest-*` branches modify `data/incidents.js` (`+6` to `+21,072` insertions; branches based on `0d59c9c7` also delete `287,171` lines by collapsing pretty-printed records to 1-line-per-wreck). Merging any of them violates catalogue protection and creates massive merge conflicts. |
| `K16-GI-03` | **MEDIUM** | **Branch-naming mismatch (`cursor/*` vs `chore/*`, ghost `cursor/phase2h-*`)**: `PHASE2J_GIT_INTEGRATION_MAP.md` and the directive expect `cursor/auto-wrecks-*` / `cursor/wikidata-ingest-*`, but `.github/workflows/auto-ingest-new-wrecks.yml` and `ingest-wikidata.yml` create `chore/auto-wrecks-*` and `chore/wikidata-ingest-*`. Exclusion filters matching `cursor/*` would fail to block `chore/*`. |
| `K16-GI-04` | **HIGH** | **Unexpected working-tree modification to tracked `tests/slug_name_map.json`**: `git status` shows `M tests/slug_name_map.json` (swapping all 10 slug-to-name test fixture entries). Committing blindly with `git add -A` would silently alter a tracked test fixture. |
| `K16-GI-05` | **MEDIUM** | **Untracked Phase 2K scratch/checkpoint files not covered by `.gitignore`**: `.gitignore` only ignores `data/enrichments/pilot/.checkpoint.json*`, leaving `data/enrichments/phase2k/scratch_k7/` (checkpoint, logs, review sheet) untracked and vulnerable to accidental commit. |
| `K16-GI-06` | **LOW** | **Stale merged local/remote branch clutter**: Local `phase2/security-and-ai-readiness` (`ae2bd933`, 3 behind `main`), 7 `origin/cursor/*` branches (67–94 behind `main`), and 26 historical `origin/chore/*` branches remain open, increasing operator error risk. |
| `K16-GI-07` | **HIGH** | **Auto-deploy on push to `main`**: `.github/workflows/deploy.yml` runs on every `push` to `main` with no path filter, deploying to Cloudflare Pages. Any premature or unvetted push to `main` triggers immediate production deployment. |

---

## 1. Local and Remote Branch Enumeration

### Commands & Actual Output

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git branch -a -vv
* main                                                 a3d075c1 [origin/main] phase2j: correct report hashes to actual commit 60018695; document empty-commit correction
  phase2/security-and-ai-readiness                     ae2bd933 phase2j: Phase 2I working-tree consolidation + Phase 2J quality-gate fix
  remotes/origin/HEAD                                  -> origin/main
  remotes/origin/chore/auto-wrecks-20261201-235324     dab503ec chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261203-050145     eb029de3 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261204-055856     ce449dbd chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261205-142317     0a15d681 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261206-142637     ba9ca9f4 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261207-170029     31bf7aec chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261208-164409     2c9f9f91 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261209-185901     ed1af58e chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261210-205343     1aabd69d chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261211-215905     2d801543 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261212-204527     80e5b2a8 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261213-195702     8f81909f chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261214-223908     c98e8f2c chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261216-011127     00d649c1 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261216-155931     ee701bb8 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261217-114152     70f55cbc chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261218-111946     3e2f6620 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261219-104720     42fc06cf chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261220-105051     3fa73666 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261221-125947     369c93a9 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261222-124224     6e020e36 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261223-122002     676137ca chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/auto-wrecks-20261224-122836     9b1f4e73 chore: auto-ingest newly documented shipwrecks
  remotes/origin/chore/wikidata-ingest-20261207-175757 94b9e37b chore: ingest newly modified Wikidata shipwrecks
  remotes/origin/chore/wikidata-ingest-20261214-235825 ac6e5f0b chore: ingest newly modified Wikidata shipwrecks
  remotes/origin/chore/wikidata-ingest-20261221-135231 b0a6ded5 chore: ingest newly modified Wikidata shipwrecks
  remotes/origin/cursor/auto-wreck-pipeline-c907       a9d47e5a Add automatic pipeline for newly documented shipwrecks
  remotes/origin/cursor/gtm-tag-c907                   bab6162e Install GTM-MBNTN2HP so Google can detect site tags
  remotes/origin/cursor/homepage-nav-fonts-c907        9cf70d9c Replace Oswald/IBM Plex with a sharper site-wide type stack
  remotes/origin/cursor/p0-foundation-c907             9b12f853 Enable GA4 analytics with measurement ID G-9R3LR5SSL3
  remotes/origin/cursor/readme-c907                    f3a17d03 Rewrite README with structure, live screenshots, and essentials
  remotes/origin/cursor/security-hardening-c907        3e6db66d Harden site security: XSS escaping, consent-gated tags, safer CI
  remotes/origin/cursor/seo-discovery-growth-17ce      057520fa test: cover SEO generation, redirects, consent, and data integrity
  remotes/origin/main                                  a3d075c1 phase2j: correct report hashes to actual commit 60018695; document empty-commit correction
```

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git ls-remote origin
a3d075c1de4707b6ea4cdf1ea56f892805fc23d3	HEAD
dab503ec8725d00782497be79b2ee73290532935	refs/heads/chore/auto-wrecks-20261201-235324
eb029de3f1f250e408bbe9bc7173c5ed724de2d2	refs/heads/chore/auto-wrecks-20261203-050145
ce449dbd5eb508b8a1f091eff3d44ddc8ba882e7	refs/heads/chore/auto-wrecks-20261204-055856
0a15d68166c4aa905cb26950b2566039680a10eb	refs/heads/chore/auto-wrecks-20261205-142317
ba9ca9f45508d0f8aae7555787e0b932d726f989	refs/heads/chore/auto-wrecks-20261206-142637
31bf7aec9458d0f5b269da31d7fe1305121144ff	refs/heads/chore/auto-wrecks-20261207-170029
2c9f9f917469d102acab53f6a743631c588d6825	refs/heads/chore/auto-wrecks-20261208-164409
ed1af58e3d2f482d63f430863730a84a800612b3	refs/heads/chore/auto-wrecks-20261209-185901
1aabd69dc6902abf3700e515dbeb6bd5e1ba00b5	refs/heads/chore/auto-wrecks-20261210-205343
2d80154321cf65ded79f8d9ca217d56cbab38d06	refs/heads/chore/auto-wrecks-20261211-215905
80e5b2a80eadfa52e3a674b962fd35e522e6459c	refs/heads/chore/auto-wrecks-20261212-204527
8f81909f83b36df2ff480b7793062c61c9397514	refs/heads/chore/auto-wrecks-20261213-195702
c98e8f2c5d150d3ceda48bd0e30609a877d7c3a0	refs/heads/chore/auto-wrecks-20261214-223908
00d649c1915c3823063179d7ecce84047bf9afaf	refs/heads/chore/auto-wrecks-20261216-011127
ee701bb87f6233258de25818ec9bcd9c4a2a1e0f	refs/heads/chore/auto-wrecks-20261216-155931
70f55cbc8df8d9846c9ccd5067cd5bef238186d4	refs/heads/chore/auto-wrecks-20261217-114152
3e2f6620b92ca98ef2b6393ca397804eba89deb3	refs/heads/chore/auto-wrecks-20261218-111946
42fc06cf36ef9614473d64a424a7bc9baa67ec44	refs/heads/chore/auto-wrecks-20261219-104720
3fa7366690415e6f127ddb202a9eb3c9e4fc83b6	refs/heads/chore/auto-wrecks-20261220-105051
369c93a9fd526e5186f27515379aa13adf943fed	refs/heads/chore/auto-wrecks-20261221-125947
6e020e36bc230c1b060607d4d8788c6c7e7e64df	refs/heads/chore/auto-wrecks-20261222-124224
676137cae66df7394c16288addef7f2f193ef1f4	refs/heads/chore/auto-wrecks-20261223-122002
9b1f4e73d0c91055d79649ec258fa8fb95c24791	refs/heads/chore/auto-wrecks-20261224-122836
94b9e37bb48f9ef006a77eb76bbbd00e463f3485	refs/heads/chore/wikidata-ingest-20261207-175757
ac6e5f0b69f098e1bfbb50d91ab7bfc9a6ad87d4	refs/heads/chore/wikidata-ingest-20261214-235825
b0a6ded543c6c13cb62b6ba6e1ead9fc990b2a56	refs/heads/chore/wikidata-ingest-20261221-135231
a9d47e5ab4ab2b0865cd2e9087caead07a35e6d0	refs/heads/cursor/auto-wreck-pipeline-c907
bab6162e9636d2fe6f55c77b40e23d3be5724998	refs/heads/cursor/gtm-tag-c907
9cf70d9c9edc841571a83142b7c0a5dec0a87279	refs/heads/cursor/homepage-nav-fonts-c907
9b12f85345c395c1bdc2767dca7c2a53ea0990fc	refs/heads/cursor/p0-foundation-c907
f3a17d03d850316cba892158c827c175280136f4	refs/heads/cursor/readme-c907
3e6db66d507a6da2800211cadb300dba90745f2c	refs/heads/cursor/security-hardening-c907
057520fa574f624d51bcc574652a8d4924f37715	refs/heads/cursor/seo-discovery-growth-17ce
a3d075c1de4707b6ea4cdf1ea56f892805fc23d3	refs/heads/main
9b12f85345c395c1bdc2767dca7c2a53ea0990fc	refs/pull/1/head
bab6162e9636d2fe6f55c77b40e23d3be5724998	refs/pull/2/head
9cf70d9c9edc841571a83142b7c0a5dec0a87279	refs/pull/3/head
057520fa574f624d51bcc574652a8d4924f37715	refs/pull/4/head
```

Also verified: `git tag -l` (empty), `git stash list` (empty), `git worktree list` (single worktree `/Users/eshtiaqahmad/ship wrech  a3d075c1 [main]`). Local remote-tracking refs match `git ls-remote origin` 1:1.

**Defect/Risk:** `K16-GI-03` (**MEDIUM**), `K16-GI-06` (**LOW**). Note that `.github/workflows/auto-ingest-new-wrecks.yml:56` (`BRANCH="chore/auto-wrecks-$(date -u +%Y%m%d-%H%M%S)"`) and `.github/workflows/ingest-wikidata.yml:49` (`BRANCH="chore/wikidata-ingest-$(date -u +%Y%m%d-%H%M%S)"`) confirm the `chore/*` prefix.

---

## 2. Commit Ancestry Verification (`--merged` vs `--no-merged`, Ahead/Behind)

### Commands & Actual Output

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git for-each-ref --format='%(refname:short) %(objectname:short)' --merged=main refs/heads refs/remotes/origin
main a3d075c1
phase2/security-and-ai-readiness ae2bd933
origin a3d075c1
origin/cursor/auto-wreck-pipeline-c907 a9d47e5a
origin/cursor/gtm-tag-c907 bab6162e
origin/cursor/homepage-nav-fonts-c907 9cf70d9c
origin/cursor/p0-foundation-c907 9b12f853
origin/cursor/readme-c907 f3a17d03
origin/cursor/security-hardening-c907 3e6db66d
origin/cursor/seo-discovery-growth-17ce 057520fa
origin/main a3d075c1
```

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && for ref in $(git for-each-ref --format='%(refname:short)' refs/heads refs/remotes/origin | grep -v 'origin/HEAD'); do
  mb=$(git merge-base main "$ref")
  counts=$(git rev-list --left-right --count "main...$ref")
  inc_commits=$(git log --oneline "main..$ref" -- data/incidents.js | wc -l | tr -d ' ')
  all_files=$(git diff --name-only "$mb..$ref" | tr '\n' ',' | sed 's/,$//')
  echo "$ref | merge_base=${mb:0:8} | main_vs_ref=$counts | inc_commits=$inc_commits | changed_since_mb=[$all_files]"
done
main | merge_base=a3d075c1 | main_vs_ref=0	0 | inc_commits=0 | changed_since_mb=[]
phase2/security-and-ai-readiness | merge_base=ae2bd933 | main_vs_ref=3	0 | inc_commits=0 | changed_since_mb=[]
origin | merge_base=a3d075c1 | main_vs_ref=0	0 | inc_commits=0 | changed_since_mb=[]
origin/chore/auto-wrecks-20261201-235324 | merge_base=d9724001 | main_vs_ref=75	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261203-050145 | merge_base=d9724001 | main_vs_ref=75	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261204-055856 | merge_base=d9724001 | main_vs_ref=75	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261205-142317 | merge_base=d9724001 | main_vs_ref=75	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261206-142637 | merge_base=d7232474 | main_vs_ref=66	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261207-170029 | merge_base=d7232474 | main_vs_ref=66	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261208-164409 | merge_base=d7232474 | main_vs_ref=66	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261209-185901 | merge_base=d7232474 | main_vs_ref=66	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261210-205343 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261211-215905 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261212-204527 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261213-195702 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261214-223908 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261216-011127 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261216-155931 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261217-114152 | merge_base=45c2a9e1 | main_vs_ref=25	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261218-111946 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261219-104720 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261220-105051 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261221-125947 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261222-124224 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261223-122002 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/auto-wrecks-20261224-122836 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/geocode_cache.json,data/incidents.js,data/ingest_state.json]
origin/chore/wikidata-ingest-20261207-175757 | merge_base=d7232474 | main_vs_ref=66	1 | inc_commits=1 | changed_since_mb=[data/incidents.js,data/ingest_state.json]
origin/chore/wikidata-ingest-20261214-235825 | merge_base=640eb978 | main_vs_ref=65	1 | inc_commits=1 | changed_since_mb=[data/incidents.js,data/ingest_state.json]
origin/chore/wikidata-ingest-20261221-135231 | merge_base=0d59c9c7 | main_vs_ref=13	1 | inc_commits=1 | changed_since_mb=[data/incidents.js,data/ingest_state.json]
origin/cursor/auto-wreck-pipeline-c907 | merge_base=a9d47e5a | main_vs_ref=82	0 | inc_commits=0 | changed_since_mb=[]
origin/cursor/gtm-tag-c907 | merge_base=bab6162e | main_vs_ref=92	0 | inc_commits=0 | changed_since_mb=[]
origin/cursor/homepage-nav-fonts-c907 | merge_base=9cf70d9c | main_vs_ref=85	0 | inc_commits=0 | changed_since_mb=[]
origin/cursor/p0-foundation-c907 | merge_base=9b12f853 | main_vs_ref=94	0 | inc_commits=0 | changed_since_mb=[]
origin/cursor/readme-c907 | merge_base=f3a17d03 | main_vs_ref=83	0 | inc_commits=0 | changed_since_mb=[]
origin/cursor/security-hardening-c907 | merge_base=3e6db66d | main_vs_ref=84	0 | inc_commits=0 | changed_since_mb=[]
origin/cursor/seo-discovery-growth-17ce | merge_base=057520fa | main_vs_ref=67	0 | inc_commits=0 | changed_since_mb=[]
origin/main | merge_base=a3d075c1 | main_vs_ref=0	0 | inc_commits=0 | changed_since_mb=[]
```

- **Contained in `main` (0 ahead):** `main`, `origin/main`, `phase2/security-and-ai-readiness` (3 behind: `4fc4d46f`, `60018695`, `a3d075c1`), and all 7 `origin/cursor/*` branches (67–94 behind).
- **Divergent / not in `main`:** All 26 `origin/chore/*` branches (each 13–75 commits behind `main`, 1 commit ahead of its merge-base).

---

## 3. Unmerged Work Inventory

### Command & Actual Output

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git for-each-ref --format='%(refname:short) %(objectname:short)' --no-merged=main refs/heads refs/remotes/origin
origin/chore/auto-wrecks-20261201-235324 dab503ec
origin/chore/auto-wrecks-20261203-050145 eb029de3
origin/chore/auto-wrecks-20261204-055856 ce449dbd
origin/chore/auto-wrecks-20261205-142317 0a15d681
origin/chore/auto-wrecks-20261206-142637 ba9ca9f4
origin/chore/auto-wrecks-20261207-170029 31bf7aec
origin/chore/auto-wrecks-20261208-164409 2c9f9f91
origin/chore/auto-wrecks-20261209-185901 ed1af58e
origin/chore/auto-wrecks-20261210-205343 1aabd69d
origin/chore/auto-wrecks-20261211-215905 2d801543
origin/chore/auto-wrecks-20261212-204527 80e5b2a8
origin/chore/auto-wrecks-20261213-195702 8f81909f
origin/chore/auto-wrecks-20261214-223908 c98e8f2c
origin/chore/auto-wrecks-20261216-011127 00d649c1
origin/chore/auto-wrecks-20261216-155931 ee701bb8
origin/chore/auto-wrecks-20261217-114152 70f55cbc
origin/chore/auto-wrecks-20261218-111946 3e2f6620
origin/chore/auto-wrecks-20261219-104720 42fc06cf
origin/chore/auto-wrecks-20261220-105051 3fa73666
origin/chore/auto-wrecks-20261221-125947 369c93a9
origin/chore/auto-wrecks-20261222-124224 6e020e36
origin/chore/auto-wrecks-20261223-122002 676137ca
origin/chore/auto-wrecks-20261224-122836 9b1f4e73
origin/chore/wikidata-ingest-20261207-175757 94b9e37b
origin/chore/wikidata-ingest-20261214-235825 ac6e5f0b
origin/chore/wikidata-ingest-20261221-135231 b0a6ded5
```

- **Local unmerged work:** None. No local branch has commits outside `main`.
- **Remote unmerged work:** 26 automated ingestion branches (23 `chore/auto-wrecks-*`, 3 `chore/wikidata-ingest-*`), 1 commit each. None contain code, test, script, or documentation changes — every unmerged commit solely mutates catalogue/ingest state files (`data/incidents.js`, `data/ingest_state.json`, and `data/geocode_cache.json`).

---

## 4. Untracked and Modified Files in Working Tree

### Commands & Actual Output

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git status --short --branch
## main...origin/main
 M tests/slug_name_map.json
?? data/enrichments/phase2k/
?? docs/wreckship-improvement/phase2k/
```

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git diff tests/slug_name_map.json
diff --git a/tests/slug_name_map.json b/tests/slug_name_map.json
index 0fb8cd42..2d4500f6 100644
--- a/tests/slug_name_map.json
+++ b/tests/slug_name_map.json
@@ -1 +1 @@
-{"dingyuan": "Dingyuan", "helen-marie": "Helen Marie", "deveonshire": "Deveonshire", "alastor": "Alastor", "james-a-wright": "James A Wright", "elwine": "Elwine", "lady-albemarle": "Lady Albemarle", "unnamed-shipwreck-canmore-290493": "Unnamed Shipwreck - Canmore 290493", "nautilus-canmore-246579": "Nautilus - Canmore 246579", "unnamed-shipwreck-canmore-324485": "Unnamed Shipwreck - Canmore 324485"}
\ No newline at end of file
+{"cornelian": "Cornelian", "pattersonian": "Pattersonian", "iron-crown": "SS Iron Crown", "dredger-no-6": "Dredger No. 6", "aspasia": "Aspasia", "unnamed-shipwreck-canmore-321899": "Unnamed Shipwreck - Canmore 321899", "nina-lisbeth-possibly": "Nina-Lisbeth (Possibly)", "horn": "Horn", "trim-canmore-282448": "Trim - Canmore 282448", "alexander-aleksander": "Alexander (Aleksander ?)"}
\ No newline at end of file
```

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && find data/enrichments/phase2k -maxdepth 3 -ls && ls -la docs/wreckship-improvement/phase2k/
24607772        0 drwxr-xr-x    6 eshtiaqahmad     staff                 192 Dec 24 22:58 data/enrichments/phase2k
24608914        0 drwxr-xr-x    7 eshtiaqahmad     staff                 224 Dec 24 22:58 data/enrichments/phase2k/scratch_k7
24608915        8 -rw-r--r--    1 eshtiaqahmad     staff                1253 Dec 24 22:58 data/enrichments/phase2k/scratch_k7/pilot_execution.log
24608927        8 -rw-r--r--    1 eshtiaqahmad     staff                 872 Dec 24 22:58 data/enrichments/phase2k/scratch_k7/pilot_summary.json
24608926        8 -rw-r--r--    1 eshtiaqahmad     staff                 323 Dec 24 22:58 data/enrichments/phase2k/scratch_k7/REVIEW_SHEET.md
24608925        8 -rw-r--r--    1 eshtiaqahmad     staff                   3 Dec 24 22:58 data/enrichments/phase2k/scratch_k7/pilot_results.json
24608919        8 -rw-r--r--    1 eshtiaqahmad     staff                  25 Dec 24 22:58 data/enrichments/phase2k/scratch_k7/.checkpoint.json.stale-20261224T165829Z
24607773        0 drwxr-xr-x    2 eshtiaqahmad     staff                  64 Dec 24 22:56 data/enrichments/phase2k/100
24607774        0 drwxr-xr-x    2 eshtiaqahmad     staff                  64 Dec 24 22:56 data/enrichments/phase2k/500
24607775        0 drwxr-xr-x    2 eshtiaqahmad     staff                  64 Dec 24 22:56 data/enrichments/phase2k/1000
total 72
-rw-r--r--@  1 eshtiaqahmad  staff  29951 Dec 24 22:58 PHASE2K_ADVERSARIAL_TEST_REPORT_K1.md
-rw-r--r--@  1 eshtiaqahmad  staff   2941 Dec 24 22:58 PHASE2K_AGENT_EXECUTION_LEDGER.md
```

Also present as gitignored (`git status --ignored -s`): `.env`, `.pytest_cache/`, `.tmpfn/`, `.wrangler/`, `data/enrichments/pilot/.checkpoint.json*`, `data/incoming/wikidata_import_*.json`, `data/quality/*.backup`, `dist/`, `node_modules/`, `scratch/`, and `__pycache__/` dirs.

**Defect/Risk:** `K16-GI-04` (**HIGH** — unexpected `tests/slug_name_map.json` modification in working tree), `K16-GI-05` (**MEDIUM** — `data/enrichments/phase2k/scratch_k7/` not gitignored).

---

## 5. Catalogue-Mutating Branch Verification (`data/incidents.js`)

### Commands & Actual Output

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && for ref in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin/chore); do
  mb=$(git merge-base main "$ref")
  stat=$(git diff --shortstat "$mb..$ref" -- data/incidents.js)
  dt=$(git show -s --format='%ci' "$ref")
  echo "$ref | $dt | mb=${mb:0:8} | $stat"
done
origin/chore/auto-wrecks-20261201-235324 | 2026-12-01 23:53:24 +0000 | mb=d9724001 |  1 file changed, 249 insertions(+)
origin/chore/auto-wrecks-20261203-050145 | 2026-12-03 05:01:45 +0000 | mb=d9724001 |  1 file changed, 248 insertions(+)
origin/chore/auto-wrecks-20261204-055856 | 2026-12-04 05:58:56 +0000 | mb=d9724001 |  1 file changed, 248 insertions(+)
origin/chore/auto-wrecks-20261205-142317 | 2026-12-05 14:23:17 +0000 | mb=d9724001 |  1 file changed, 247 insertions(+)
origin/chore/auto-wrecks-20261206-142637 | 2026-12-06 14:26:37 +0000 | mb=d7232474 |  1 file changed, 244 insertions(+)
origin/chore/auto-wrecks-20261207-170029 | 2026-12-07 17:00:29 +0000 | mb=d7232474 |  1 file changed, 244 insertions(+)
origin/chore/auto-wrecks-20261208-164409 | 2026-12-08 16:44:09 +0000 | mb=d7232474 |  1 file changed, 240 insertions(+)
origin/chore/auto-wrecks-20261209-185901 | 2026-12-09 18:59:01 +0000 | mb=d7232474 |  1 file changed, 240 insertions(+)
origin/chore/auto-wrecks-20261210-205343 | 2026-12-10 20:53:43 +0000 | mb=640eb978 |  1 file changed, 235 insertions(+)
origin/chore/auto-wrecks-20261211-215905 | 2026-12-11 21:59:05 +0000 | mb=640eb978 |  1 file changed, 232 insertions(+)
origin/chore/auto-wrecks-20261212-204527 | 2026-12-12 20:45:27 +0000 | mb=640eb978 |  1 file changed, 229 insertions(+)
origin/chore/auto-wrecks-20261213-195702 | 2026-12-13 19:57:02 +0000 | mb=640eb978 |  1 file changed, 228 insertions(+)
origin/chore/auto-wrecks-20261214-223908 | 2026-12-14 22:39:08 +0000 | mb=640eb978 |  1 file changed, 228 insertions(+)
origin/chore/auto-wrecks-20261216-011127 | 2026-12-16 01:11:27 +0000 | mb=640eb978 |  1 file changed, 226 insertions(+)
origin/chore/auto-wrecks-20261216-155931 | 2026-12-16 15:59:31 +0000 | mb=640eb978 |  1 file changed, 226 insertions(+)
origin/chore/auto-wrecks-20261217-114152 | 2026-12-17 11:41:52 +0000 | mb=45c2a9e1 |  1 file changed, 226 insertions(+)
origin/chore/auto-wrecks-20261218-111946 | 2026-12-18 11:19:47 +0000 | mb=0d59c9c7 |  1 file changed, 21070 insertions(+), 287171 deletions(-)
origin/chore/auto-wrecks-20261219-104720 | 2026-12-19 10:47:21 +0000 | mb=0d59c9c7 |  1 file changed, 21070 insertions(+), 287171 deletions(-)
origin/chore/auto-wrecks-20261220-105051 | 2026-12-20 10:50:51 +0000 | mb=0d59c9c7 |  1 file changed, 21072 insertions(+), 287171 deletions(-)
origin/chore/auto-wrecks-20261221-125947 | 2026-12-21 12:59:48 +0000 | mb=0d59c9c7 |  1 file changed, 21072 insertions(+), 287171 deletions(-)
origin/chore/auto-wrecks-20261222-124224 | 2026-12-22 12:42:25 +0000 | mb=0d59c9c7 |  1 file changed, 21072 insertions(+), 287171 deletions(-)
origin/chore/auto-wrecks-20261223-122002 | 2026-12-23 12:20:03 +0000 | mb=0d59c9c7 |  1 file changed, 21072 insertions(+), 287171 deletions(-)
origin/chore/auto-wrecks-20261224-122836 | 2026-12-24 12:28:37 +0000 | mb=0d59c9c7 |  1 file changed, 21072 insertions(+), 287171 deletions(-)
origin/chore/wikidata-ingest-20261207-175757 | 2026-12-07 17:57:57 +0000 | mb=d7232474 |  1 file changed, 6 insertions(+)
origin/chore/wikidata-ingest-20261214-235825 | 2026-12-14 23:58:25 +0000 | mb=640eb978 |  1 file changed, 26 insertions(+)
origin/chore/wikidata-ingest-20261221-135231 | 2026-12-21 13:52:32 +0000 | mb=0d59c9c7 |  1 file changed, 20937 insertions(+), 287171 deletions(-)
```

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && for ref in phase2/security-and-ai-readiness $(git for-each-ref --format='%(refname:short)' refs/remotes/origin/cursor); do
  echo "$ref: $(git diff --shortstat main...$ref)"
done
phase2/security-and-ai-readiness: 
origin/cursor/auto-wreck-pipeline-c907: 
origin/cursor/gtm-tag-c907: 
origin/cursor/homepage-nav-fonts-c907: 
origin/cursor/p0-foundation-c907: 
origin/cursor/readme-c907: 
origin/cursor/security-hardening-c907: 
origin/cursor/seo-discovery-growth-17ce: 
```

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && shasum -a 256 data/incidents.js && git show main:data/incidents.js | shasum -a 256 && git show main:data/incidents.js | wc -l && git show origin/chore/auto-wrecks-20261224-122836:data/incidents.js | wc -l
a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb  data/incidents.js
a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb  -
  287174
   21075
```

- **Result:** Exactly the **26** `origin/chore/auto-wrecks-*` (23) and `origin/chore/wikidata-ingest-*` (3) branches modify `data/incidents.js`. All `origin/cursor/*` branches and `phase2/security-and-ai-readiness` have zero three-dot diff against `main` (already integrated).
- **Defect/Risk:** `K16-GI-02` (**HIGH**), `K16-GI-03` (**MEDIUM**).

---

## 6. Phase 2K Start Base Verification

### Commands & Actual Output

```text
$ cd "/Users/eshtiaqahmad/ship wrech " && git rev-parse HEAD main origin/main && git log -n 4 --oneline --decorate
a3d075c1de4707b6ea4cdf1ea56f892805fc23d3
a3d075c1de4707b6ea4cdf1ea56f892805fc23d3
a3d075c1de4707b6ea4cdf1ea56f892805fc23d3
a3d075c1 (HEAD -> main, origin/main, origin/HEAD) phase2j: correct report hashes to actual commit 60018695; document empty-commit correction
60018695 phase2j: verification reports + git integration map
4fc4d46f Merge phase2/security-and-ai-readiness into main
ae2bd933 (phase2/security-and-ai-readiness) phase2j: Phase 2I working-tree consolidation + Phase 2J quality-gate fix
```

- **Confirmed true Phase 2K start base:** `a3d075c1de4707b6ea4cdf1ea56f892805fc23d3` (`a3d075c1`).
- **Why directive differed:** `60018695` was the initial Phase 2J reports commit; `a3d075c1` immediately followed it on `main` and `origin/main` to update `PHASE2J_FINAL_REPORT.md` and `PHASE2J_GIT_INTEGRATION_MAP.md` (`2 files changed, 8 insertions(+), 5 deletions(-)`).
- **Defect/Risk:** `K16-GI-01` (**MEDIUM**).

---

## 7. Safe Git Integration Plan (Design Only — Not Executed)

1. **Pre-branch Working-Tree Triage (resolve `K16-GI-04`, `K16-GI-05`):**
   - Inspect why `tests/slug_name_map.json` was modified in the working tree; restore with `git checkout -- tests/slug_name_map.json` unless an explicit Phase 2K task intentionally owns that change and documents why all 10 fixtures changed.
   - Move/keep runtime logs and stale checkpoints out of commit scope (`data/enrichments/phase2k/scratch_k7/.checkpoint.json.stale-*`, `pilot_execution.log`, etc.). Optionally add `data/enrichments/**/.checkpoint.json*` to `.gitignore`.
2. **Branch Creation:**
   - Create `phase2/phase2k-controlled-enrichment` directly from `main` at `a3d075c1de4707b6ea4cdf1ea56f892805fc23d3`:
     `git checkout -b phase2/phase2k-controlled-enrichment a3d075c1`
   - Note: `phase2/**` matches `.github/workflows/phase2-tests.yml` (`on.push.branches: ['phase2/**']`) and does **not** trigger `.github/workflows/deploy.yml` (`main` only).
3. **Commit Scope (Strict Allowlist / Denylist):**
   - **Include (atomic logical commits):**
     1. Code/test/CI fixes & `.gitignore` hardening (if any).
     2. Approved Phase 2K controlled enrichment outputs under `data/enrichments/phase2k/{100,500,1000}/` (only vetted artifacts, excluding `scratch_k7/` runtime checkpoints/logs).
     3. Phase 2K audit & verification docs under `docs/wreckship-improvement/phase2k/`.
   - **Strictly Exclude:**
     - `data/incidents.js` (must remain SHA-256 `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`).
     - All 26 `origin/chore/auto-wrecks-*` and `origin/chore/wikidata-ingest-*` branches (`K16-GI-02`).
     - Secrets/runtime/build dirs (`.env`, `dist/`, `node_modules/`, `scratch/`, `scratch_k7/`).
4. **Merge Strategy:**
   - Push `phase2/phase2k-controlled-enrichment` to `origin` first (`git push -u origin phase2/phase2k-controlled-enrichment`) and verify `phase2-tests.yml` passes on GitHub Actions.
   - When Phase 2K passes all GO gates, merge into `main` using `git merge --no-ff phase2/phase2k-controlled-enrichment` (preserving an explicit Phase 2K merge boundary consistent with Phase 2J's `4fc4d46f`).
   - Do **not** merge, cherry-pick, or rebase any `origin/chore/*` branch into `phase2/phase2k-controlled-enrichment` or `main`.
5. **Push Preconditions (before `git push origin main` — addresses `K16-GI-07`):**
   - `git rev-parse origin/main` still equals `a3d075c1de4707b6ea4cdf1ea56f892805fc23d3` (or fast-forward verified).
   - `shasum -a 256 data/incidents.js` == `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` and `git diff a3d075c1..HEAD -- data/incidents.js` is empty.
   - `git status --short` is clean (zero untracked leftovers or unintended `tests/slug_name_map.json` edits).
   - All local test suites + `.github/workflows/phase2-tests.yml` pass on `phase2/phase2k-controlled-enrichment`.
   - Explicit Phase 2K orchestrator/user sign-off obtained prior to `git push origin main` (no `--force` push), acknowledging that pushing to `main` triggers Cloudflare Pages deployment via `.github/workflows/deploy.yml`.
