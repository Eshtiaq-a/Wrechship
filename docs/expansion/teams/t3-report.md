# T3 stories — template/UI+test report

Role: template/UI+test (only remaining T3 builder).
Branch: `expansion/t3-ui`.

## Built

- `scripts/build_stories.py` generates crawlable HTML from `data/expansion/stories/research/*.json` and `verification/*.json`.
- Six pages: `/stories/` plus `titanic`, `wilhelm-gustloff`, `lusitania`, `estonia`, `dona-paz`.
- Render rule: verdict `pass` uses historian text; verdict `fix` uses `corrected_text` exactly; any other verdict is dropped.
- Estonia catalogue link is `/wreck/estonia/` (MS Estonia).

## Change request for Integration / architect

Do not treat this PR as editing shared files. Please wire:

1. `scripts/build.mjs`
   - After static copies, run `python3 scripts/build_stories.py` **or** copy the committed `stories/` tree.
   - Add `'stories'` to the directory copy list (alongside `compare`, `about`, …) so `dist/stories/**` is published.
2. Sitemap (`scripts/generate_sitemaps.py` / `sitemap-pages.xml`)
   - `https://www.wreckship.me/stories/`
   - `https://www.wreckship.me/stories/titanic/`
   - `https://www.wreckship.me/stories/wilhelm-gustloff/`
   - `https://www.wreckship.me/stories/lusitania/`
   - `https://www.wreckship.me/stories/estonia/`
   - `https://www.wreckship.me/stories/dona-paz/`
3. Optional homepage nav entry for `/stories/` (owned by Integration).

`/timeline/` and `/quiz/` are linked from the stories UI; those routes land with T2/T7.
