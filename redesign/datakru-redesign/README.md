# DataKru Redesign Kit

Everything you need to ship the new DataKru identity. Built from a design research brief, grounded in how Palantir, Anthropic, Databricks, Sierra, and Perplexity actually constructed their identities.

**Primary recommendation:** typography-first wordmark identity with a reserved diagrammatic optics mark for favicon contexts. Ink + bone palette with a single rust accent. Read `docs/design-philosophy.md` before making any changes to the system.

---

## Folder structure

```
datakru-redesign/
├── logo/              Master wordmark and mark files (SVG + PNG)
├── favicon/           Full favicon suite (ICO, SVG, PNG at every size)
├── brand/             tokens.css — single source of truth for the system
├── web-assets/        head snippet, manifest, OG image, landing page starter
└── docs/              design-philosophy.md — read this first
```

---

## Five-minute quickstart

### 1. Drop the favicons into your site root

Copy everything from `favicon/` into a `/favicon/` folder at your site root (or wherever your static assets live). Copy `web-assets/site.webmanifest` to your site root as `site.webmanifest`.

### 2. Paste the head snippet

Open `web-assets/head-snippet.html`. Copy its contents into the `<head>` of every page on datakru.com. Update the canonical URL, title, and description on a per-page basis.

### 3. Wire up the design tokens

Copy `brand/tokens.css` into your stylesheet folder. Import it once, globally:

```html
<link rel="stylesheet" href="/brand/tokens.css">
```

Now every CSS variable (`--dk-ink`, `--dk-font-display`, `--dk-space-6`, etc.) is available site-wide. Never hardcode a hex value or a font stack anywhere else.

### 4. Use the wordmark

In any header, nav, or lockup:

```html
<a href="/" class="dk-nav-brand">datakru<span style="color: var(--dk-accent)">.</span></a>
```

Or, if you prefer the SVG:

```html
<img src="/logo/datakru-wordmark-primary.svg" alt="DataKru" height="32">
```

### 5. Ship the landing page

`web-assets/index.html` is a complete, working landing page using the tokens. Copy it into your site as a starting point and adapt the copy. It's ~200 lines, fully responsive, dark-mode-aware, zero dependencies beyond Google Fonts.

---

## File reference

### Logos (`/logo/`)

| File | Use for |
|---|---|
| `datakru-wordmark-primary.svg` | Default logo — site header, email signature, docs |
| `datakru-wordmark-inverted.svg` | Same mark on dark backgrounds |
| `datakru-wordmark-mono-black.svg` | Single-color reproduction — print, embossing, fax |
| `datakru-wordmark-mono-white.svg` | Single-color reproduction on dark |
| `datakru-mark-primary.svg` | The optics glyph — favicon contexts only |
| `datakru-mark-inverted.svg` | Optics glyph on dark |
| `datakru-mark-mono-black.svg` | Optics glyph, single-color |

Each SVG has a matching PNG at 1200px wide (wordmarks) or 512px square (marks) for contexts where SVG isn't supported — Slack avatars, older email clients, etc.

### Favicons (`/favicon/`)

| File | Use for |
|---|---|
| `favicon.ico` | Legacy browsers, Windows taskbar |
| `favicon.svg` | Modern browsers — crispest at every zoom |
| `favicon-16x16.png` → `favicon-512x512.png` | Explicit PNG fallbacks at every common size |
| `apple-touch-icon.png` | iOS home-screen icon (180×180, with corner radius baked in) |
| `apple-touch-icon.svg` | SVG master for the Apple icon |

The `head-snippet.html` wires all of these up correctly in the right order.

### Brand system (`/brand/`)

| File | Use for |
|---|---|
| `tokens.css` | All CSS variables — colors, type, spacing, radii, motion |

### Web assets (`/web-assets/`)

| File | Use for |
|---|---|
| `head-snippet.html` | Drop-in `<head>` for every page |
| `site.webmanifest` | PWA manifest — enables install-to-homescreen |
| `og-image.png` | 1200×630 social sharing card |
| `og-image.svg` | Editable master of the OG image |
| `index.html` | Complete working landing page starter |

### Documentation (`/docs/`)

| File | Use for |
|---|---|
| `design-philosophy.md` | The "why" behind every decision — read before modifying anything |

---

## The palette, at a glance

| Name | Hex | Use |
|---|---|---|
| Ink | `#0A0E1A` | Primary foreground (light mode), primary background (dark mode) |
| Bone | `#F5F1E8` | Primary background (light mode), primary foreground (dark mode) |
| Signal | `#C1440E` | Accent. At most once per view. Never for body text. |
| Signal warm | `#E8823A` | The rust accent as it appears on dark backgrounds |
| Ash | `#6B6054` | Secondary text, dividers |

No tech blue. No gradient. No hexagon. No swirl. Those are strategic refusals, not oversights.

---

## The type stack

- **Display / headings:** Inter Tight, weight 500, tight negative tracking
- **Body:** Inter, weight 400, neutral tracking
- **Mono / metrics / code:** JetBrains Mono, weight 400

All three are open-source, loaded from Google Fonts in the head snippet, and self-host-ready if you prefer. No commercial licenses, no paid fonts. Swap-in candidates if you ever want to upgrade: Söhne (for body), Styrene A (for display) — both from Klim / Commercial Type, both commercial.

---

## Before you ship anything new

From `design-philosophy.md`, the test:

1. Would Palantir, Anthropic, or Sierra ship this?
2. Could an AI image model have produced this in three seconds?
3. Would it survive reproduction in grayscale on a letterhead?
4. Is there a single reason — not a vibe, a reason — for every element?

If any answer is wrong, rework before shipping.

---

## Questions, feedback, forks

aditya.padhi@datakru.com

Built on work by Anthropic (Geist), Palantir (in-house), Cohere (Pentagram), Perplexity (Smith & Diction), Sierra (Ben Barry + Bakken & Bæck). Standing on shoulders.
