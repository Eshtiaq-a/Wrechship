# T7 query contract — Knowledge Challenge

Owner: `expansion/t7/data` (implemented on `expansion/t7-data` because git cannot store both `expansion/t7` and `expansion/t7/data`).

Consumers: T7 UI (`/quiz/`), T7 tests, QA.

## Inputs

`buildQuiz(index, difficulty, seed)` reads the expansion index contract from `OWNERSHIP.md`:

Row fields: `slug, name, year|null, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`.

Accepted index shapes: `Row[]`, `{ rows: Row[] }`, `{ wrecks: Row[] }`.

Until the shared generator lands, fixtures may also carry `sea` as an alias of `seaId`. `deaths: null` is Unknown. `deaths: 0` is recorded zero. Range `deathsText` values are excluded.

Optional: `setQuizBank(bank)` loads `data/expansion/quiz/bank.json` so easy/medium quizzes can mix curated items. `buildQuiz` still runs with three arguments if the bank is not attached; notable/deadliest membership then depends on `row.notable` / `row.deadliest` flags or an attached bank.

## Output

```js
{
  questions: [{
    id, prompt, choices: [4], answerIndex, explanation,
    facts: [{ field, value, slug }],
    links: ["/wreck/<slug>/"],
    citation: null | { slug, source, quote }
  }]
}
```

Same `index` + `difficulty` + `seed` always yields the same questions, choice order, and `answerIndex`.

Default length: 10. If the pool cannot fill 10 honest items, fewer are returned.

## Difficulty

| Value | Pool |
|---|---|
| `easy` | notable_histories slugs and/or deadliest slugs from `bank.json` |
| `medium` | every index row |
| `hard` | rows that are not notable and not deadliest |

## Question types (known fields only)

| Type | Eligible rows | Answer rule |
|---|---|---|
| `year` | `year` known (exact-date or year-known) | catalogue year |
| `sea` | named sea only | catalogue sea / seaId; never `international waters` or truncated fragments (`of Europe`, `Africa`, …) |
| `cls` | class known and not `cargo` / `cargo_merchant` | catalogue class; cargo may appear only as a distractor |
| `deaths` | integer `deaths`, including recorded `0` | catalogue integer; ranges and Unknown excluded |
| `sankFirst` | four wrecks, four distinct known years | name of the earliest year |
| `region` | `regionId` or derivable lat/lon box | derived region label; explanation must say derived |

Distractors are real values from other rows in the same pool. A distractor must not equal the correct value.

Cause, conflict, and country are not asked. Curated items may quote a sourced sentence; generated items do not invent those fields.

## Curated bank

`data/expansion/quiz/bank.json`:

- `notableSlugs`: keys from `data/notable_histories.json`
- `deadliestSlugs`: top 25 notable rows by integer deaths, duplicate numbered slugs collapsed to the canonical slug
- `questions[]`: optional curated items, each with `citation.quote` copied from notable_histories or the catalogue `desc`

Canonical story slugs: `titanic`, `wilhelm-gustloff`, `lusitania`, `estonia`, `dona-paz`. Do not use `estonia-2` or `lusitania-3`.

## Honesty

- Unknown year → no year / sankFirst question for that row
- Unknown deaths → no casualty question; never coerce to 0
- Recorded 0 remains 0
- Region is derived and labelled derived
- No invented dates, coordinates, country, cause, or conflict

## UI notes

T7 UI owns `/quiz/`, `localStorage` scores, and difficulty URL state (`difficulty`). Data modules do not parse `location.search`.

Suggested boot: load index → `setQuizBank(bank)` → `buildQuiz(index, difficulty, seed)`.
