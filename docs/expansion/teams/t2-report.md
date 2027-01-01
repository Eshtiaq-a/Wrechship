# T2 Timeline — team report

**Lead branch:** `expansion/t2-lead`  
**PR:** expansion/t2-lead → expansion/t2  
**Route:** `/timeline/`

Phase 1 query, contract, and page shell. Review fixes: no production fixture; honesty note once; census from index/meta at runtime; no added colours.

## Tests

```
node tests/expansion/t2/lead_query.test.mjs
node tests/expansion/t2/lead_url.test.mjs
node tests/expansion/t2/lead_page.test.mjs
```

## Limitations

Shared index/JS/CSS and `ui.js` are not on this branch. Index load failure shows an error plus hub links. Integration still owns `build.mjs` and sitemaps.
