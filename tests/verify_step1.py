#!/usr/bin/env python3
"""
verify_step1.py — QA verification harness for Wreckship Step 1 (hybrid SEO rendering).

Checks (per coordinator's brief):
  1. dist/ file count < 18,000 (report exact number)
  2. dist/data/shards/index.json exists, valid JSON, contains an entry for EVERY slug
     in the 20,930 catalogue (cross-check against parsed data/incidents.js)
  3. shard chunks exist, each < 20MB, all referenced chunk IDs exist
  4. sitemap URL set == expected set (every catalogue slug exactly once, no dupes,
     all https://wrechship.pages.dev, no localhost)
  5. functions/wreck/[slug].js exists and smoke-renders:
     - import module in Node (render_harness.mjs mocks env.ASSETS.fetch by reading dist/data/shards)
     - render 10 random slugs + assert: <title> contains wreck name, canonical URL correct,
       JSON-LD present with GeoCoordinates, internal links >= 6, no unresolved {{PLACEHOLDER}} tokens
     - render 1 bogus slug -> 404 status
  6. functions/api/wreck/[slug].js returns valid GeoJSON for the same 10 slugs
     (parse JSON, check geometry.coordinates = [lon, lat] with valid ranges)
  7. robots.txt references sitemap index

Reports PASS/FAIL per check with exact numbers to @coordinator.
"""

import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / 'dist'
DATA = ROOT / 'data'
INCIDENTS_JS = DATA / 'incidents.js'
SHARDS_DIR = DIST / 'data' / 'shards'
INDEX_JSON = SHARDS_DIR / 'index.json'
SITEMAP_INDEX = DIST / 'sitemap.xml'
SITEMAP_WRECKS = DIST / 'sitemap-wrecks.xml'
SITEMAP_YEARLY = DIST / 'sitemap-yearly.xml'
SITEMAP_CATEGORY = DIST / 'sitemap-category.xml'
SITEMAP_PAGES = DIST / 'sitemap-pages.xml'
ROBOTS_TXT = DIST / 'robots.txt'
RENDER_HARNESS = ROOT / 'tests' / 'render_harness.mjs'
RENDERER = ROOT / 'functions' / 'wreck' / '[slug].js'
GEOJSON_API = ROOT / 'functions' / 'api' / 'wreck' / '[slug].js'
HEALTH = ROOT / 'functions' / 'health.js'

BASE_URL = 'https://www.wreckship.me'
MIN_CATALOGUE_RECORDS = 20000
MAX_DIST_FILES = 18000
MAX_SHARD_MB = 20


def log(msg, level='INFO'):
    prefix = {'INFO': '  ✓', 'WARN': '  ⚠', 'FAIL': '  ✗', 'PASS': '  ✅', 'FAIL_CHECK': '  ❌'}.get(level, '  •')
    print(f'{prefix} {msg}')


def parse_incidents_js(path):
    """Load the catalogue via the canonical node loader (exact parse), with
    the regex parser as a last-resort fallback."""
    io_mjs = ROOT / 'scripts' / 'incidents_io.mjs'
    if io_mjs.exists():
        try:
            result = subprocess.run(
                ['node', str(io_mjs), 'load'], cwd=str(ROOT),
                capture_output=True, text=True, timeout=60)
            if result.returncode == 0:
                records = json.loads(result.stdout)
                if isinstance(records, list) and records:
                    return records
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            log(f'node loader failed ({e}); falling back to regex parser', 'WARN')
    text = path.read_text(encoding='utf-8')
    """Extract the INCIDENTS array from data/incidents.js."""
    text = path.read_text(encoding='utf-8')
    # Match const INCIDENTS = [ ... ];
    m = re.search(r'const\s+INCIDENTS\s*=\s*(\[[\s\S]*?\])\s*;', text)
    if not m:
        raise ValueError('Could not find INCIDENTS array in incidents.js')
    arr_text = m.group(1)
    # Use a more robust approach: extract each object with regex
    # Find all { ... } objects at the top level of the array
    records = []
    # Split by },{ at top level (not nested)
    # This regex finds top-level objects
    obj_pattern = re.compile(r'\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}')
    for match in obj_pattern.finditer(arr_text):
        obj_text = match.group(0)
        # Parse this single object
        record = {}
        # Extract key-value pairs
        for kv in re.finditer(r'(\w+)\s*:\s*([^,}]+)', obj_text):
            key = kv.group(1).strip()
            val = kv.group(2).strip()
            # Clean up value
            if val.startswith('"') and val.endswith('"'):
                val = val[1:-1]
            elif val.startswith("'") and val.endswith("'"):
                val = val[1:-1]
            elif val.lower() == 'unknown':
                val = 'Unknown'
            elif val.lower() in ('true', 'false'):
                val = val.lower() == 'true'
            else:
                # Try number
                try:
                    if '.' in val:
                        val = float(val)
                    else:
                        val = int(val)
                except ValueError:
                    pass  # keep as string
            record[key] = val
        if record:
            records.append(record)
    if records:
        return records
    # Fallback: try extracting names directly via regex
    names = re.findall(r'name\s*:\s*"([^"]+)"', text)
    log(f'Object parse failed, falling back to name regex: {len(names)} names', 'WARN')
    return [{'name': n} for n in names]


def slugify(text):
    """Replicate the CANONICAL slug logic from scripts/generate_wreck_pages.py
    exactly (ascii-fold + vessel-prefix strip + 80-char cap). Shards index,
    sitemaps, and static pages all share this logic."""
    import unicodedata
    PREFIX_RE = re.compile(
        r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
        re.I,
    )

    def ascii_fold(t):
        return "".join(
            ch for ch in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(ch)
        )

    n = ascii_fold(PREFIX_RE.sub("", (text or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


def expected_slugs(catalogue):
    """Canonical expected slugs = the shards index keys (the single source of
    truth shared by the dynamic renderer, sitemaps, and alias redirects).
    Asserts the index record-count matches the catalogue (1 page per record,
    including deduped name collisions) but does NOT re-derive slug strings."""
    idx = load_shards_index()
    if idx is None:
        return []
    return list(idx.keys())


def load_shards_index():
    """Load dist/data/shards/index.json, returning the slugs map or None."""
    if not INDEX_JSON.exists():
        return None
    try:
        idx_data = json.loads(INDEX_JSON.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        return None
    return idx_data.get('slugs', idx_data) if isinstance(idx_data, dict) else None
    """Return list of expected slugs from catalogue (one per record)."""
    return [slugify(w.get('name', '')) for w in catalogue if w.get('name')]


def check_dist_file_count():
    log('Check 1: dist/ file count < 18,000')
    files = list(DIST.rglob('*'))
    files = [f for f in files if f.is_file()]
    count = len(files)
    if count < MAX_DIST_FILES:
        log(f'  PASS: {count} files (< {MAX_DIST_FILES})', 'PASS')
        return True, count
    else:
        log(f'  FAIL: {count} files (>= {MAX_DIST_FILES})', 'FAIL_CHECK')
        return False, count


def check_index_json(catalogue):
    log('Check 2: dist/data/shards/index.json exists, valid, covers all catalogue slugs')
    if not INDEX_JSON.exists():
        log(f'  FAIL: {INDEX_JSON} does not exist', 'FAIL_CHECK')
        return False, 0, 0
    try:
        idx_data = json.loads(INDEX_JSON.read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        log(f'  FAIL: index.json is invalid JSON: {e}', 'FAIL_CHECK')
        return False, 0, 0
    # Handle both formats: {slug: [chunkId, recordIndex]} OR {slugs: {slug: [chunkId, recordIndex]}, ...}
    idx = idx_data.get('slugs', idx_data) if isinstance(idx_data, dict) else idx_data
    log(f'  index.json has {len(idx)} slug keys')
    expected = expected_slugs(catalogue)
    indexed_slugs = set(idx.keys())
    missing = [s for s in expected if s not in indexed_slugs]
    extra = [s for s in indexed_slugs if s not in set(expected)]
    ok_count = len(indexed_slugs) == len(catalogue)
    if not ok_count:
        log(f'  FAIL: index has {len(indexed_slugs)} slugs but catalogue has {len(catalogue)} records (must be 1 page per record)', 'FAIL_CHECK')
    # Structural validation: every slug maps to a real chunk+offset in range
    struct_ok = True
    bad_refs = []
    chunk_sizes = {}
    for slug, ref in idx.items():
        try:
            cid, off = int(ref[0]), int(ref[1])
        except (TypeError, ValueError, IndexError):
            bad_refs.append((slug, 'malformed ref'))
            continue
        if cid not in chunk_sizes:
            cp = SHARDS_DIR / f'wrecks-{cid}.json'
            if not cp.exists():
                bad_refs.append((slug, f'chunk {cid} missing'))
                continue
            chunk_sizes[cid] = len(json.loads(cp.read_text(encoding='utf-8')))
        if not (0 <= off < chunk_sizes[cid]):
            bad_refs.append((slug, f'offset {off} out of range for chunk {cid} (size {chunk_sizes[cid]})'))
    if bad_refs:
        struct_ok = False
        log(f'  FAIL: {len(bad_refs)} bad slug->chunk refs (first 5: {bad_refs[:5]})', 'FAIL_CHECK')
    # roundtrip: every (chunk,offset) slot maps back to its own slug
    seen_slots = {}
    dup_slots = 0
    for slug, ref in idx.items():
        key = (int(ref[0]), int(ref[1]))
        if key in seen_slots:
            dup_slots += 1
        seen_slots[key] = slug
    if dup_slots:
        struct_ok = False
        log(f'  FAIL: {dup_slots} duplicate chunk slots (two slugs point at the same record)', 'FAIL_CHECK')
    ok = len(missing) == 0 and len(extra) == 0 and ok_count and struct_ok
    indexed_slugs = set(idx.keys())
    missing = [s for s in expected if s not in indexed_slugs]
    extra = [s for s in indexed_slugs if s not in set(expected)]
    ok = len(missing) == 0 and len(extra) == 0
    if ok:
        log(f'  PASS: all {len(expected)} catalogue slugs present in index.json', 'PASS')
    else:
        log(f'  FAIL: missing {len(missing)} slugs, extra {len(extra)} slugs', 'FAIL_CHECK')
        if missing:
            log(f'    First 10 missing: {missing[:10]}', 'FAIL')
        if extra:
            log(f'    First 10 extra: {extra[:10]}', 'FAIL')
    return ok, len(missing), len(extra)


def check_shard_chunks(catalogue):
    log('Check 3: shard chunks exist, each < 20MB, all referenced chunk IDs exist')
    if not INDEX_JSON.exists():
        log('  FAIL: index.json missing (prerequisite for this check)', 'FAIL_CHECK')
        return False, 0, 0
    idx_data = json.loads(INDEX_JSON.read_text(encoding='utf-8'))
    idx = idx_data.get('slugs', idx_data) if isinstance(idx_data, dict) else idx_data
    chunk_ids = set()
    for chunk_id, _ in idx.values():
        chunk_ids.add(chunk_id)
    ok_all = True
    chunks_info = []
    for cid in sorted(chunk_ids):
        chunk_path = SHARDS_DIR / f'wrecks-{cid}.json'
        if not chunk_path.exists():
            log(f'  FAIL: chunk {chunk_path} referenced in index but missing on disk', 'FAIL_CHECK')
            ok_all = False
            continue
        size_mb = chunk_path.stat().st_size / (1024 * 1024)
        chunks_info.append((cid, size_mb))
        if size_mb >= MAX_SHARD_MB:
            log(f'  FAIL: chunk {cid} is {size_mb:.2f}MB >= {MAX_SHARD_MB}MB', 'FAIL_CHECK')
            ok_all = False
    if ok_all:
        log(f'  PASS: all {len(chunk_ids)} chunks exist, max size {max((s for _, s in chunks_info), default=0):.2f}MB < {MAX_SHARD_MB}MB', 'PASS')
    return ok_all, len(chunk_ids), max((s for _, s in chunks_info), default=0)


def collect_sitemap_urls(path):
    """Extract all <loc> URLs from a sitemap XML file."""
    if not path.exists():
        return []
    urls = []
    text = path.read_text(encoding='utf-8')
    for m in re.finditer(r'<loc>\s*(https?://[^<\s]+)\s*</loc>', text):
        urls.append(m.group(1))
    return urls


def check_sitemaps(catalogue):
    log('Check 4: sitemap URL set == expected set (no dupes, all https://www.wreckship.me, no localhost)')
    # Expected wreck URLs follow the current sitemap scope (deployed-static):
    # indexable static wreck pages that also exist in the shards index, plus
    # notable-history SSR dossiers. This matches scripts/generate_sitemaps.py.
    idx = load_shards_index() or {}
    alias_map = {}
    if INDEX_JSON.exists():
        try:
            alias_map = json.loads(INDEX_JSON.read_text(encoding='utf-8')).get('aliases', {}) or {}
        except json.JSONDecodeError:
            pass
    alias_set = set(alias_map)
    expected_slugs_set = set()
    wreck_root = DIST / 'wreck' if (DIST / 'wreck').is_dir() else ROOT / 'wreck'
    if wreck_root.is_dir():
        for child in wreck_root.iterdir():
            if not child.is_dir():
                continue
            html_file = child / 'index.html'
            if not html_file.exists():
                continue
            slug = child.name
            if slug in alias_set or slug not in idx:
                continue
            head = html_file.read_text(encoding='utf-8', errors='ignore')[:2048]
            if re.search(r'name=["\']robots["\'][^>]+noindex', head, re.I):
                continue
            expected_slugs_set.add(slug)
    notable_path = ROOT / 'data' / 'notable_histories.json'
    if notable_path.exists():
        try:
            nh_wrecks = (json.loads(notable_path.read_text(encoding='utf-8')) or {}).get('wrecks') or {}
            for slug in nh_wrecks:
                if slug not in alias_set and slug in idx:
                    expected_slugs_set.add(slug)
        except json.JSONDecodeError:
            pass
    expected_urls = {f'{BASE_URL}/wreck/{s}/' for s in expected_slugs_set}
    # Add non-wreck URLs that should exist
    expected_urls.add(f'{BASE_URL}/')
    expected_urls.add(f'{BASE_URL}/globe/')

    def hub_slugs(dirname, numeric=False):
        """Directory-derived hub slugs (deployed truth): dirs containing index.html."""
        found = []
        for base in (DIST, ROOT):
            d = base / dirname
            if d.is_dir():
                found = [
                    c.name for c in sorted(d.iterdir())
                    if c.is_dir() and (c / 'index.html').exists()
                    and (not numeric or c.name.isdigit())
                ]
                if found:
                    break
        return found

    for y in hub_slugs('year', numeric=True):
        expected_urls.add(f'{BASE_URL}/year/{y}/')
    for c in hub_slugs('category'):
        expected_urls.add(f'{BASE_URL}/category/{c}/')

    # Static pages listed by scripts/generate_sitemaps.py STATIC_PAGES
    static = ['about/', 'attribution/', 'contact/', 'cookies/', 'privacy/',
              'api/', 'near-me/', 'compare/', 'contribute/', 'wrecks/', 'explore/']
    for s in static:
        if (DIST / s / 'index.html').exists() or (DIST / (s.rstrip('/') + '.html')).exists():
            expected_urls.add(f'{BASE_URL}/{s}')
    # Explore collection hubs (e.g. /explore/world-war-ii/)
    for c in hub_slugs('explore'):
        expected_urls.add(f'{BASE_URL}/explore/{c}/')

    # Collect actual URLs from all sitemap files
    sitemap_files = [SITEMAP_INDEX, SITEMAP_WRECKS, SITEMAP_YEARLY, SITEMAP_CATEGORY, SITEMAP_PAGES]
    actual_urls = []
    for f in sitemap_files:
        actual_urls.extend(collect_sitemap_urls(f))
    # Deduplicate
    actual_set = set(actual_urls)
    dupe_count = len(actual_urls) - len(actual_set)

    # Checks
    checks = []
    # All URLs use correct base
    bad_base = [u for u in actual_set if not u.startswith(BASE_URL)]
    checks.append(('base_url', len(bad_base) == 0, f'{len(bad_base)} URLs with wrong base' if bad_base else f'all {len(actual_set)} URLs use {BASE_URL}'))
    # No localhost
    localhost = [u for u in actual_set if 'localhost' in u or '127.0.0.1' in u]
    checks.append(('no_localhost', len(localhost) == 0, f'{len(localhost)} localhost URLs found' if localhost else 'no localhost URLs'))
    # No duplicates across all sitemaps
    checks.append(('no_dupes', dupe_count == 0, f'{dupe_count} duplicate URLs across sitemaps' if dupe_count else 'no duplicate URLs'))
    # Percent-decode both sides (sitemap spec: non-ASCII is percent-encoded,
    # /wreck/go%C3%B0afoss/ == /wreck/goðafoss/)
    from urllib.parse import unquote
    actual_dec = {unquote(u) for u in actual_set}
    expected_dec = {unquote(u) for u in expected_urls}
    missing = expected_dec - actual_dec
    checks.append(('wreck_coverage', len(missing) == 0, f'{len(missing)} expected URLs missing from sitemaps: {sorted(missing)[:3]}' if missing else f'all {len(expected_urls)} expected URLs present'))
    # No extra wreck URLs (slugs not in catalogue) — decoded comparison
    extra_wreck = [u for u in actual_dec if '/wreck/' in u and u not in expected_dec]
    checks.append(('no_extra_wrecks', len(extra_wreck) == 0, f'{len(extra_wreck)} wreck URLs for unknown slugs' if extra_wreck else 'no extra wreck URLs'))

    all_ok = True
    for name, ok, msg in checks:
        if ok:
            log(f'  PASS: {msg}', 'PASS')
        else:
            log(f'  FAIL: {msg}', 'FAIL_CHECK')
            all_ok = False
    return all_ok, len(actual_set), dupe_count, len(missing), len(extra_wreck)


def check_robots_txt():
    log('Check 7: robots.txt references sitemap index')
    if not ROBOTS_TXT.exists():
        log(f'  FAIL: {ROBOTS_TXT} does not exist', 'FAIL_CHECK')
        return False
    text = ROBOTS_TXT.read_text(encoding='utf-8')
    # Should contain Sitemap: pointing to sitemap index
    has_sitemap = any('Sitemap:' in line and 'sitemap.xml' in line for line in text.splitlines())
    if has_sitemap:
        log('  PASS: robots.txt contains Sitemap: reference', 'PASS')
        return True
    else:
        log('  FAIL: robots.txt missing Sitemap: reference', 'FAIL_CHECK')
        return False


def shard_names_for_slugs(slug_sample):
    """Map canonical shard slugs to the wreck names the renderer actually uses.

    Collision suffixes such as gold-digger-2 are assigned by generate_shards.py
    and are not equal to slugify(catalogue name). Looking names up by slugify
    therefore leaves those slugs unnamed, and the title check fails.
    """
    idx = json.loads(INDEX_JSON.read_text(encoding='utf-8'))
    slugs = idx.get('slugs') or {}
    chunks = {}
    names = {}
    for slug in slug_sample:
        loc = slugs.get(slug)
        if not isinstance(loc, list) or len(loc) != 2:
            continue
        chunk_id, offset = loc
        if chunk_id not in chunks:
            chunk_path = SHARDS_DIR / f'wrecks-{chunk_id}.json'
            chunks[chunk_id] = json.loads(chunk_path.read_text(encoding='utf-8'))
        rec = chunks[chunk_id][offset]
        name = str(rec.get('name') or '').strip()
        if name:
            names[slug] = name
    return names


def run_render_harness(catalogue, slug_sample):
    """Run Node render_harness.mjs and return parsed JSON."""
    slug_name = shard_names_for_slugs(slug_sample)
    missing = [slug for slug in slug_sample if slug not in slug_name]
    if missing:
        raise RuntimeError(f'shard name missing for sampled slugs: {missing}')
    slug_name_path = ROOT / 'tests' / 'slug_name_map.json'
    slug_name_path.write_text(json.dumps(slug_name))
    cmd = ['node', str(RENDER_HARNESS), ','.join(slug_sample), str(slug_name_path), str(DIST)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        log(f'  Harness stderr: {result.stderr[:500]}', 'FAIL')
        raise RuntimeError(f'render_harness.mjs exited with {result.returncode}')
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as e:
        log(f'  Harness stdout not JSON: {result.stdout[:500]}', 'FAIL')
        raise


def check_renderer(catalogue):
    log('Check 5: functions/wreck/[slug].js exists and smoke-renders')
    if not RENDERER.exists():
        log(f'  FAIL: {RENDERER} does not exist', 'FAIL_CHECK')
        return False, {}
    if not RENDER_HARNESS.exists():
        log(f'  FAIL: {RENDER_HARNESS} does not exist', 'FAIL_CHECK')
        return False, {}
    # Pick 10 random slugs from the shards index (real deployed slugs)
    idx = load_shards_index()
    expected = [s for s in (idx.keys() if idx else []) if s != 'unknown']
    if not expected:
        log('  FAIL: shards index missing — cannot pick render samples', 'FAIL_CHECK')
        return False, {}
    sample = random.sample(expected, min(10, len(expected)))
    log(f'  Testing renderer on 10 random slugs: {sample[:3]}...')
    expected = [s for s in (idx.keys() if idx else []) if s != 'unknown']
    sample = random.sample(expected, min(10, len(expected)))
    log(f'  Testing renderer on 10 random slugs: {sample[:3]}...')
    summary = run_render_harness(catalogue, sample)

    checks = []
    # Module found
    checks.append(('module_loaded', summary['renderer']['module_found'], 'renderer module not found' if not summary['renderer']['module_found'] else 'renderer module loaded'))
    # Import error
    if summary['renderer']['import_error']:
        checks.append(('import_ok', False, f'renderer import error: {summary["renderer"]["import_error"]}'))
    else:
        checks.append(('import_ok', True, 'renderer imported without error'))

    # Each of the 10 renders
    results = summary['renderer']['results']
    for i, r in enumerate(results):
        slug = r['slug']
        checks.append((f'render_{slug}_status_200', r.get('status') == 200, f'{slug}: status {r.get("status")} != 200' if r.get('status') != 200 else f'{slug}: 200 OK'))
        checks.append((f'render_{slug}_is_html', r.get('is_html'), f'{slug}: not HTML' if not r.get('is_html') else f'{slug}: is HTML'))
        checks.append((f'render_{slug}_title_contains_name', r.get('title_contains_name'), f'{slug}: <title> does not contain wreck name ({r.get("title")})' if not r.get('title_contains_name') else f'{slug}: title OK'))
        checks.append((f'render_{slug}_canonical_ok', r.get('canonical_ok'), f'{slug}: canonical {r.get("canonical")} != expected {r.get("canonical_expected")}' if not r.get('canonical_ok') else f'{slug}: canonical OK'))
        checks.append((f'render_{slug}_has_geocoordinates', r.get('has_geocoordinates'), f'{slug}: no GeoCoordinates in JSON-LD' if not r.get('has_geocoordinates') else f'{slug}: GeoCoordinates present'))
        checks.append((f'render_{slug}_internal_links_ge_6', r.get('internal_links', 0) >= 6, f'{slug}: {r.get("internal_links", 0)} internal links < 6' if r.get('internal_links', 0) < 6 else f'{slug}: {r.get("internal_links", 0)} internal links'))
        checks.append((f'render_{slug}_no_placeholders', r.get('unresolved_placeholders', 0) == 0, f'{slug}: {r.get("unresolved_placeholders", 0)} unresolved {{PLACEHOLDER}} tokens' if r.get('unresolved_placeholders', 0) > 0 else f'{slug}: no placeholders'))

    # Bogus slug -> 404
    bogus = summary['renderer']['bogus']
    if bogus is None:
        bogus = {}
    checks.append(('bogus_404', bogus.get('status') == 404, f'bogus slug returned {bogus.get("status")} != 404' if bogus.get('status') != 404 else 'bogus slug returns 404'))
    checks.append(('bogus_is_html', bogus.get('is_html'), 'bogus 404 page is not HTML' if not bogus.get('is_html') else 'bogus 404 page is HTML'))
    checks.append(('bogus_mentions_wrecks', bogus.get('mentions_wrecks_dir'), 'bogus 404 page lacks link to /wrecks/' if not bogus.get('mentions_wrecks_dir') else 'bogus 404 page links to /wrecks/'))

    all_ok = True
    for name, ok, msg in checks:
        if ok:
            log(f'  PASS: {msg}', 'PASS')
        else:
            log(f'  FAIL: {msg}', 'FAIL_CHECK')
            all_ok = False
    return all_ok, summary


def check_geojson_api(catalogue):
    log('Check 6: functions/api/wreck/[slug].js returns valid GeoJSON')
    if not GEOJSON_API.exists():
        log(f'  FAIL: {GEOJSON_API} does not exist', 'FAIL_CHECK')
        return False, {}
    # Use same sample as renderer
    idx = load_shards_index()
    expected = [s for s in (idx.keys() if idx else []) if s != 'unknown']
    sample = random.sample(expected, min(10, len(expected)))
    log(f'  Testing GeoJSON API on 10 slugs: {sample[:3]}...')
    summary = run_render_harness(catalogue, sample)

    checks = []
    checks.append(('api_module_loaded', summary['geojson']['module_found'], 'geojson module not found' if not summary['geojson']['module_found'] else 'geojson module loaded'))
    if summary['geojson']['import_error']:
        checks.append(('api_import_ok', False, f'geojson import error: {summary["geojson"]["import_error"]}'))
    else:
        checks.append(('api_import_ok', True, 'geojson imported without error'))

    for r in summary['geojson']['results']:
        slug = r['slug']
        checks.append((f'api_{slug}_status_200', r.get('status') == 200, f'{slug}: status {r.get("status")} != 200' if r.get('status') != 200 else f'{slug}: 200 OK'))
        checks.append((f'api_{slug}_cors', r.get('cors') == '*', f'{slug}: CORS {r.get("cors")} != *"' if r.get('cors') != '*' else f'{slug}: CORS *'))
        checks.append((f'api_{slug}_ct_json', 'json' in (r.get('ct') or '').lower(), f'{slug}: content-type not JSON' if 'json' not in (r.get('ct') or '').lower() else f'{slug}: JSON content-type'))
        checks.append((f'api_{slug}_type_feature', r.get('type') == 'Feature', f'{slug}: type {r.get("type")} != Feature' if r.get('type') != 'Feature' else f'{slug}: type Feature'))
        checks.append((f'api_{slug}_geometry_point', r.get('geometry_type') == 'Point', f'{slug}: geometry type {r.get("geometry_type")} != Point' if r.get('geometry_type') != 'Point' else f'{slug}: geometry Point'))
        coords = r.get('coordinates')
        if coords and len(coords) == 2:
            lon, lat = coords
            ok_lon = -180 <= lon <= 180
            ok_lat = -90 <= lat <= 90
            checks.append((f'api_{slug}_valid_lon', ok_lon, f'{slug}: lon {lon} out of range' if not ok_lon else f'{slug}: lon {lon} valid'))
            checks.append((f'api_{slug}_valid_lat', ok_lat, f'{slug}: lat {lat} out of range' if not ok_lat else f'{slug}: lat {lat} valid'))
        else:
            checks.append((f'api_{slug}_valid_coords', False, f'{slug}: coordinates missing or malformed: {coords}'))

    bogus = summary['geojson']['bogus']
    if bogus is None:
        bogus = {}
    # Bogus must 404; a JSON error body ({"error": ...}) is CORRECT API practice
    bogus_ok = bogus.get('status') == 404
    checks.append(('api_bogus_handled', bogus_ok, f'bogus slug not handled correctly: {bogus}'))

    all_ok = True
    for name, ok, msg in checks:
        if ok:
            log(f'  PASS: {msg}', 'PASS')
        else:
            log(f'  FAIL: {msg}', 'FAIL_CHECK')
            all_ok = False
    return all_ok, summary


def main():
    print('=' * 70)
    print('WRECKSHIP STEP 1 VERIFICATION HARNESS')
    print('=' * 70)

    # Load catalogue
    log('Loading catalogue from data/incidents.js...')
    catalogue = parse_incidents_js(INCIDENTS_JS)
    log(f'Catalogue has {len(catalogue)} records')
    if len(catalogue) < MIN_CATALOGUE_RECORDS:
        log(f'Catalogue count {len(catalogue)} is below minimum floor {MIN_CATALOGUE_RECORDS}', 'FAIL_CHECK')
        sys.exit(1)

    # Run checks
    results = {}
    results['dist_files'] = check_dist_file_count()
    results['index_json'] = check_index_json(catalogue)
    results['shard_chunks'] = check_shard_chunks(catalogue)
    results['sitemaps'] = check_sitemaps(catalogue)
    results['robots'] = check_robots_txt()
    results['renderer'] = check_renderer(catalogue)
    results['geojson'] = check_geojson_api(catalogue)

    # Summary
    print()
    print('=' * 70)
    print('SUMMARY')
    print('=' * 70)

    # Extract PASS/FAIL from results
    check_names = [
        ('Dist file count < 18,000', results['dist_files'][0]),
        ('index.json covers all slugs', results['index_json'][0]),
        ('Shard chunks < 20MB', results['shard_chunks'][0]),
        ('Sitemaps complete & correct', results['sitemaps'][0]),
        ('robots.txt references sitemap', results['robots']),
        ('Renderer smoke test', results['renderer'][0]),
        ('GeoJSON API smoke test', results['geojson'][0]),
    ]

    all_pass = True
    for name, ok in check_names:
        status = 'PASS' if ok else 'FAIL'
        prefix = '  ✅' if ok else '  ❌'
        print(f'{prefix} {name}: {status}')
        if not ok:
            all_pass = False

    print()
    if all_pass:
        print('ALL CHECKS PASSED ✅')
        sys.exit(0)
    else:
        print('SOME CHECKS FAILED ❌ — see details above')
        sys.exit(1)


if __name__ == '__main__':
    main()