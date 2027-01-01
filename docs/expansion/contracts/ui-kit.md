# UI kit contract

Owner: design-system (`expansion/shared/design-system`).

Visual source: homepage (`index.html` + `assets/assets/system.css`, `ui/cards.css`, `motion/motion.css`, `layout/layout.css`). Expansion pages load those files, then `assets/expansion/expansion.css`. Helpers: `assets/expansion/ui-kit.js`.

Existing `pages.css` hub selectors stay unchanged. Homepage tokens are copied, not restyled.

## Homepage → token mapping

| Homepage source | Token / value |
|---|---|
| `index.html` `:root --p-bg` | `#0a0d14` |
| `index.html` `:root --p-surface` | `#131824` |
| `index.html` `:root --p-ink` | `#e9edf3` |
| `index.html` `:root --p-muted` | `#8891a1` |
| `index.html` `:root --p-accent` / `--p-action` | `#5ab9fc` |
| `index.html` `:root --p-accent-ink` / `--p-action-ink` | `#0a0d14` |
| `index.html` `:root --font-display` | Funnel Display |
| `index.html` `:root --font-text` | Funnel Sans |
| `index.html` `:root --font-mono` | DM Mono |
| `index.html` `:root --display-weight` / `--display-tracking` | `400` / `-0.03em` |
| `html[data-radius="sharp"]` in `system.css` | `--r-sm 4px`, `--r-md 6px`, `--r-lg 8px`, `--r-btn 4px` |
| `system.css --s-1`…`--s-6` | `4/8/12/16/24/32px` |
| `system.css --btn-h` | `44px` |
| `system.css --ease` / `--dur` | `cubic-bezier(.2,.8,.2,1)` / `180ms` |
| `system.css --container` / `--gut` | `1280px` / `80px` (24px at 390) |
| `system.css .btn--primary` | action fill, action-ink text |
| `system.css .btn--secondary` | bg fill, `--line-strong` border |
| `system.css .pill` | 32px, 999px radius, `--line` border |
| `system.css :focus-visible` | 2px solid `--action`, offset 2px |
| `cards.css .card` | surface, 1px line, `--r-lg`, inset highlight |
| `index.html header.nav` | navy gradient, blur 16px, `rgba(90,185,252,.14)` hairline |
| `index.html header.nav .nav__link` | `#a7afc0`, Plus Jakarta Sans 14.5/500 |
| `index.html header.nav .btn--primary` | `#2548f5` pill CTA, hover `#3355ff` |
| `index.html .wg-card` | `rgba(90,185,252,.16)` border, `0 24px 60px rgba(0,0,0,.42)` |
| `motion.css --m-ease` | same as `--ease`; hover uses transform/opacity only |
| `motion.css` reduced motion | colour stays; no translate/scale |

`--wx-*` aliases of the same homepage values live additively on `pages.css :root`.

## CSS classes

| Class | Role |
|---|---|
| `body.wx-page` + `header.nav` | Homepage header/nav |
| `.wx-main`, `.wx-hero` | Page hero (Funnel Display h1, `.pill` kicker) |
| `.wx-layout`, `.wx-panel`, `.wx-filters` | Filter + results |
| `.wx-chip[aria-pressed]` | Pill chips |
| `.wx-select`, `.wx-input`, `.wx-range`, `.wx-toggle` | Filter controls |
| `.wx-btn-primary`, `.wx-btn-secondary` | Homepage button pair |
| `.wx-card`, `.wx-results` | Result cards |
| `.wx-table` | Data table; at 390px each row becomes a stacked card via `td[data-label]` |
| `.wx-pager`, `.wx-page-btn` | Pagination / load more |
| `.wx-empty`, `.wx-skeleton` | Empty and loading |
| `.wx-badge-unknown` | Unknown. Missing is not zero |
| `.wx-badge-derived` | Derived period/region/ocean |
| `.wx-badge-unavailable` | Unavailable field |
| `.wx-sources` | Attribution |
| `.wx-callout-fact`, `.wx-callout-interpret` | Stories |
| `.wx-progress`, `.wx-progress-track`, `.wx-progress-fill` | Challenges / Quiz; fill uses homepage `--p-accent` |
| `.wx-dialog`, `.wx-backdrop`, `.wx-toast` | Sheet with dim backdrop, click/Esc close, focus trap; toast sits below the sheet |

## `ui-kit.js`

```js
el(tag, attrs, children)
openPanel(panel, { labelledBy, returnFocus }?)
closePanel(panel?)
toast(message, { tone, duration }?)
setProgress(bar, value, max?)
prefersReducedMotion()
init(root?)
```

`el()` writes text nodes only. `style` and `on*` are ignored. No `eval`, no `innerHTML`.

`init` also toggles `header.nav.is-open` from `.nav__toggle`.

`openPanel` shows `.wx-backdrop`, traps focus, and closes on Escape or backdrop click.

## Demo

`docs/expansion/contracts/ui-kit-demo.html` (not shipped). Compare with `/` at 1440 and 390.
