# T8 Challenges report

Role: T8 dev+test  
Branch: `expansion/t8-dev`  
Route: `/challenges/`

Built 12 curated challenges from expansion-index rules and existing `/explore/` collections. Progress is `localStorage` only (`wreckship:challenges:v1`). A target counts when the visitor follows its link from `/challenges/`. Wreck templates were not edited.

## Change requests

1. Integration: copy `challenges/` in `scripts/build.mjs`, add `/challenges/` to sitemaps and homepage nav. T8 did not edit those files.
2. Architect: optional tiny opt-in script on `/wreck/` pages if progress should count visits that did not start on `/challenges/`. Not added.
3. T1: `/discover/` is linked with shared URL keys; the route may still be unpublished on this branch.
4. T3: `/stories/<slug>/` is linked for the five canonical stories; those pages may still be unpublished.
5. Discover `ocean=` matches exact ocean ids. Baltic challenge links every `baltic-sea*` ocean id.

## Tests

`node --test tests/expansion/t8/rules.test.mjs tests/expansion/t8/progress.test.mjs`  
`node tests/expansion/t8/smoke.test.mjs`  
`npm run test:globe-smoke`
