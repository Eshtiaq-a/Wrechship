# T7 Knowledge Challenge — UI+test report

Role: T7 UI+test (`expansion/t7-ui`)
Branch: `expansion/t7-ui` → `expansion/t7`

`/quiz/` runs a 10-question Knowledge Challenge on the expansion index. `buildQuiz` reads columns-v1 through shared `normalizeIndex`. Casualty questions use `deathsKind === "integer"` only.

## Change request (Integration)

`scripts/build.mjs` does not copy `quiz/` into `dist/`. Please add `quiz` to the page-directory list. The sitemap entry for `https://www.wreckship.me/quiz/` is also Integration-owned. Homepage nav was left unchanged.

## Tests

- `node --test tests/expansion/t7/*.test.mjs` — 19 pass
- Headless Chrome smoke at 1440 and 390 — displayed answers verify against the index; seed is deterministic; zero console errors
- `npm run test:globe-smoke` — pass

## Known limitations

- Story questions still link to `/wreck/<slug>/` until T3 ships `/stories/<slug>/`.
- Share URLs use `?d=&seed=&score=` as specified. Shared `url-state.js` still lists `difficulty` rather than `d` / `seed` / `score`.
