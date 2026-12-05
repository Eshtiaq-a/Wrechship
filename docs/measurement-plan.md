# Measurement plan (consent-gated)

Analytics load only after `analytics_storage=granted` via Consent Mode v2.

## Product events

| Event | When | Allowed dimensions |
| --- | --- | --- |
| `record_view` | Record page load | `record_slug`, `category`, `template_version` |
| `map_open_from_record` | “Explore on the 3D map” click | `record_slug`, `category` |
| `directory_to_record_click` | Directory/collection → record | `record_slug`, `referral_class` |
| `search_used` | Globe search used | year/category buckets only — **never raw query text** |
| `filter_used` | Globe filter chips/years | `category`, `year_from_bucket`, `year_to_bucket` |
| `on_this_day_opened` | On This Day opened | `match_count_bucket` |
| `on_this_day_to_record` | On This Day → record | `record_slug` |
| `share_initiated` | Share control | `record_slug`, `method` (`native`/`copy`) |

Implementer: `analytics.js` → `WreckshipAnalytics.track`.

## Funnel to review

Organic landing → engaged record/directory visit → map exploration → second record view.

## 30 / 60 / 90 day checks

1. **30 days:** indexed Explore + record URLs, Search Console impressions/CTR, consent grant rate, `record_view` volume.
2. **60 days:** non-branded organic landings, `map_open_from_record` rate, CWV for `/`, `/wrecks/`, sample `/wreck/*`, `/explore/*`.
3. **90 days:** collection landing quality, share usage, second-record depth, prune thin pages if any underperform.

Manual: verify Google Search Console + Bing Webmaster Tools property ownership outside this repo (HTML verification file already present).
