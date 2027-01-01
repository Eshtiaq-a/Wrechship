# UI kit contract

Owner: design-system (`expansion/shared/design-system`).

Load order on expansion pages: `pages.css` → `assets/expansion/expansion.css` → feature `page.css`. Optional helpers: `assets/expansion/ui-kit.js`.

Do not restyle homepage tokens. Existing `pages.css` selectors keep their current visual output. New tokens live on `:root` with a `wx-` prefix.

## Tokens (additive, `pages.css`)

`--bg #0a0b10`, `--accent #4fa8ff`, `--ferry #2dd4bf` stay canonical.

New: `--wx-radius-sm|md|lg`, `--wx-focus`, `--wx-focus-offset`, `--wx-space-1`…`--wx-space-6`, `--wx-shadow`, `--wx-unknown-*`, `--wx-derived-*`, `--wx-fact-border`, `--wx-interpret-border`, `--wx-danger`, `--wx-ok`, `--wx-target`.

Secondary copy uses `--text-dim` (`#94a3b8`). Do not use `--text-faint` for essential kit text (fails WCAG AA on `--bg` / `--panel-solid`).

## CSS classes

| Class | Role |
|---|---|
| `.wx-shell` | Expansion page width (max 1120px) |
| `.wx-page-header`, `.wx-kicker`, `.wx-lede`, `.wx-meta` | Page header |
| `.wx-layout` | Filter + results; stacks under 860px |
| `.wx-panel`, `.wx-filters`, `.wx-fieldset`, `.wx-field`, `.wx-label` | Filter panel |
| `.wx-chip[aria-pressed]` | Filter chips |
| `.wx-select`, `.wx-input`, `.wx-range`, `.wx-range-row`, `.wx-toggle` | Selects, ranges, toggles |
| `.wx-btn`, `.wx-btn-primary`, `.wx-btn-secondary`, `.wx-btn-ghost` | Buttons |
| `.wx-results`, `.wx-card`, `.wx-card-title`, `.wx-card-meta` | Result list/card |
| `.wx-table-wrap`, `.wx-table` | Data table; stacks at `max-width: 390px` using `td[data-label]` |
| `.wx-pager`, `.wx-pager-nav`, `.wx-page-btn`, `.wx-pager-status` | Pagination |
| `.wx-btn` “Load more” | Load-more control |
| `.wx-empty` | Empty state |
| `.wx-skeleton`, `.wx-skel`, `.wx-skel-lg\|md\|sm` | Loading skeleton (`aria-hidden`, parent `aria-busy="true"`) |
| `.wx-badge-unknown` | Unknown value. Missing is not zero |
| `.wx-badge-derived` | Derived period/region/ocean |
| `.wx-sources`, `.wx-source-note` | Source / attribution |
| `.wx-callout-fact`, `.wx-callout-interpret` | Stories: fact vs interpretation |
| `.wx-progress`, `.wx-progress-wrap`, `.wx-progress-label` | Challenges / Quiz |
| `.wx-dialog` | Focus-managed panel (`openPanel` / `closePanel`) |
| `.wx-toast-region`, `.wx-toast` | Live region + toast |
| `.wx-sr-only` | Visually hidden text |

Unknown deaths stay labelled Unknown. Recorded `0` is shown as `0`.

## `ui-kit.js` API (`window.WreckshipUI`)

```js
el(tag, attrs, children) -> Element
openPanel(panel, { labelledBy, returnFocus }?)
closePanel(panel?)
toast(message, { tone, duration }?)
setProgress(bar, value, max?)
prefersReducedMotion() -> boolean
init(root?)
```

`el()` rules:

- Strings and numbers become text nodes (escaped by the DOM).
- `attrs.text` sets `textContent`.
- `class` / `className`, boolean attributes, `dataset` allowed.
- `style` and `on*` attributes are ignored.
- No `eval`, no `innerHTML`.

Focus: `openPanel` stores the previous focus, moves focus into the panel, traps Tab, closes on Escape, restores focus.

`init` binds `.wx-chip[aria-pressed]`, `[data-wx-action="toast"]`, `[data-wx-open]`, `[data-wx-close]`. Auto-runs when `<body data-wx-kit>` is present.

## Markup notes

Chips: `<button type="button" class="wx-chip" aria-pressed="false">Ferry</button>`.

Table cells at 390px: `<td data-label="Year">1912</td>`.

Unknown: `<span class="wx-badge wx-badge-unknown">Unknown</span>`.

Derived: `<span class="wx-badge wx-badge-derived">Derived</span>`.

Progress: native `<progress class="wx-progress" max="10" value="4">`.

Toast region: `<div class="wx-toast-region" aria-live="polite" aria-relevant="additions"></div>`.

## Demo

Review page (not copied to `dist/`): `docs/expansion/contracts/ui-kit-demo.html`.

## Honesty

The kit never invents catalogue facts. Feature UIs must pass Unknown through as Unknown.
