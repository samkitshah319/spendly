---
name: frontend-design
description: Spendly's design system and rules for building or restyling pages (Jinja templates in templates/, styles in static/css/style.css). Use before creating a new page such as profile or dashboard, adding UI to an existing template, or writing any CSS for this project.
argument-hint: "[page or component to design, e.g. profile page]"
---

# Spendly frontend design

Design or build: `$ARGUMENTS`

Spendly should feel calm and editorial: warm off-white paper, near-black ink, one deep green accent, serif headlines and plenty of space. Every new page should look like it shipped together with `landing.html`, `login.html` and `terms.html`.

## Before you write anything

1. Read `templates/base.html` and the template closest to what you're building:
   - Signed-in pages with data: `landing.html` (the `.dash` mock-up shows what in-app UI should look like)
   - Forms: `login.html`, `register.html`
   - Long text: `terms.html`
2. Search `static/css/style.css` for an existing class before adding a new one. Reuse comes first.
3. If the page needs data, check which fields actually exist in `database/db.py`. Don't design around columns that aren't there.

## Tech rules

- Plain Jinja + one stylesheet (`static/css/style.css`) + optional vanilla JS in `static/js/main.js`. No CSS frameworks, no icon fonts, no JS libraries, no inline `style=""`, no `<style>` blocks in templates.
- Every page does `{% extends "base.html" %}` and fills `title` (format `Page — Spendly`) and `content`.
- Use `url_for(...)` for links and static files, never hard-coded paths.
- Keep Jinja auto-escaping on. Never use `|safe` on user data (names, descriptions).
- Templates don't compute anything. Totals, counts and grouping happen in Python (`database/db.py` or the route) and are passed in.
- Money is in rupees with Indian digit grouping: `₹1,234.50`, `₹12,34,567.00`. Use the `inr` Jinja filter (added in Step 4), not `"{:,.2f}"`, which groups in thousands. Dates are stored as `YYYY-MM-DD`; show them with the `nice_date` filter as `8 Dec 2026`.

## Design tokens (`:root` in style.css)

Use the variables only. Don't add new hex colours; if one is truly needed, add a variable to `:root` first.

| Role | Variable |
| --- | --- |
| Page background | `--paper` (`#f7f6f3`) |
| Section band / subtle fill | `--paper-warm` |
| Cards | `--paper-card` (white) |
| Main text | `--ink`; secondary `--ink-soft`; labels and meta `--ink-muted`; placeholders `--ink-faint` |
| Brand / primary action / positive | `--accent` (deep green), tint `--accent-light` |
| Highlight / second data series | `--accent-2` (amber), tint `--accent-2-light` |
| Errors / destructive | `--danger`, tint `--danger-light` |
| Lines | `--border`; lighter dividers `--border-soft` |
| Radius | `--radius-sm` 6px (buttons, inputs), `--radius-md` 12px (cards), `--radius-lg` 20px (large panels) |
| Width | `--max-width` 1200px (app pages), `--auth-width` 440px (narrow forms), 760px (reading pages) |

Chart and category colours, in order: `--accent`, `--accent-2`, `#7d9cc4`, `#9b7aa0` (the `.dot-1`…`.dot-4` classes). If more are needed, add them as variables.

## Typography

- **Headlines:** `var(--font-display)` (DM Serif Display), only for the page title and big hero numbers. Page title size `clamp(2rem, 4.5vw, 3rem)`, `letter-spacing: -0.02em`. Emphasis is `<em>` in `--accent` italic, as in the hero.
- **Everything else:** `var(--font-body)` (DM Sans), weights 400/500/600 only.
- Section headings: body font, 1.1–1.25rem, weight 600.
- Labels and meta: 0.8–0.875rem, `--ink-muted`.
- Eyebrow / badge: copy `.hero-badge` / `.legal-badge` (uppercase, 0.75rem, `letter-spacing: 0.08em`, pill, accent tint).
- Numbers in tables and stat cards: `font-variant-numeric: tabular-nums`.

## Components to reuse

| Need | Use |
| --- | --- |
| Primary action | `.btn-primary` (add `.btn-lg` for hero size) |
| Secondary action | `.btn-ghost` |
| Full-width form submit | `.btn-submit` |
| Card | `--paper-card` background, `1px solid var(--border)`, `--radius-md`, padding 1.5–2rem; see `.auth-card`, `.feature-card` |
| Icon tile | `.feature-icon` (accent tint square with a stroked SVG) |
| Form field | `.form-group` > `label` + `.form-input` |
| Error / success message | `.auth-error`, `.auth-success` with `role="alert"` |
| Flash messages | loop `get_flashed_messages()` the way `login.html` does |
| Legend / list rows | `.dash-legend` pattern: rows split by `--border-soft`, value right-aligned and bold |

If a reused class has a misleading name for its new job (such as `.auth-error` on the profile page), add a neutral alias (`.alert-error`) next to it in the CSS rather than copying the rules.

**Icons** are inline SVG, `viewBox="0 0 24 24"`, `fill: none; stroke: currentColor; stroke-width: 1.8`, round caps and joins, and `aria-hidden="true"`. Copy the style from `landing.html`.

## Layout

- App pages: `<section class="<page>-section">` with padding `3rem 2rem 4rem`, then an inner container `max-width: var(--max-width); margin: 0 auto`.
- Page header: optional badge, serif title, one muted subtitle line, then `margin-bottom: 2rem`.
- Grids: CSS grid with `gap: 1.5rem`. Stat cards `repeat(auto-fit, minmax(200px, 1fr))`. Two-column content `1.6fr 1fr` (main + side).
- Spacing in `rem`, on a 0.25rem scale. Sections breathe: 2–3rem between blocks.
- Depth comes from borders, not shadows. The only shadow is the hover lift `0 10px 30px rgba(0,0,0,0.06)` with `translateY(-2px)`, and only on clickable cards.
- Motion: `transition: … 0.2s` on colour, border and transform. Nothing longer, nothing that bounces.

## Responsive

Use the two existing breakpoints and add your rules inside the existing `@media` blocks at the bottom of the file:

- `max-width: 900px`: multi-column grids go to one column (or 2 for stat cards), side columns stack under the main one.
- `max-width: 600px`: section padding `2rem 1rem 3rem`, card padding 1.25rem, tables become stacked rows or scroll inside a wrapper (`overflow-x: auto`), and the page must not scroll sideways.

## Empty, error and edge states

Design these together with the happy path:

- **No data yet:** a card with a muted sentence and a `.btn-primary` to the next action (such as "Add your first expense"), never a blank area or `₹0.00` tables.
- **Long text:** names and descriptions wrap or truncate with `text-overflow: ellipsis`; they must never push the layout wider.
- **Large numbers:** `₹12,34,567.00` still fits its stat card at 360px wide.

## Accessibility

- One `<h1>` per page, headings in order, landmarks (`<section>`, `<nav>`, `<table>` with `<th scope>`) used for what they mean.
- Text contrast at least 4.5:1. `--ink-faint` is for placeholders only, never real text.
- Every input has a `<label for>`. Visible focus: `:focus-visible` with an accent outline or underline.
- Don't use colour alone to carry meaning; pair it with text or an icon.

## Section headers in style.css

Add new CSS in its own block with the file's header style, placed before the `@media` blocks:

```css
/* ------------------------------------------------------------------ */
/* Profile                                                             */
/* ------------------------------------------------------------------ */
```

Prefix classes with the page name (`.profile-header`, `.profile-stat`) so they don't clash.

## When you're done

Check the result against this list and say which items you could not verify:

- [ ] Only `:root` variables for colour, radius and fonts; no inline styles
- [ ] Existing components reused where they fit
- [ ] Works at 1200px, 900px, and 360px wide without sideways scroll
- [ ] Empty state designed and reachable
- [ ] User data auto-escaped; no `|safe`
- [ ] `pytest` still passes

Then ask the user to check it in the browser (`python app.py`, http://localhost:5001), at desktop width and in a narrow window.
