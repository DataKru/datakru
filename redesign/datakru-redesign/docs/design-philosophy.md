# DataKru — Design Philosophy

*Version 1.0 · April 2026*

---

## 1. The thesis

DataKru looks the way it does because of a deliberate act of refusal.

Every premium data and AI brand of the last decade — Palantir, Anthropic, Databricks, Stripe, Linear, Sierra, Perplexity — became premium by refusing the defaults of its category. They are not blue. They do not use gradient orbs. They do not cycle hexagons. They lead with typography, not symbols. Their palettes are warm or earthen, not cool and digital. Their marks survive at sixteen pixels because they are flat, solid, and rule-bound.

DataKru is positioned in that lineage. Every visual choice in this system is the counter-move to what a generic data or AI startup would do.

## 2. What we refuse

These are not aesthetic preferences. They are strategic refusals.

- **No tech blue.** The color of Facebook, LinkedIn, PayPal, Salesforce, Atlassian, IBM. Safe, invisible, and the signal we are not sending. We use ink and bone.
- **No gradient.** Not in the mark, not in the hero, not as a background. Gradients bake trends into artefacts and date themselves the moment the trend passes. Our marks reproduce identically in print, embossing, grayscale fax, and 16-pixel favicons.
- **No hexagon, no swirling rosette, no orb, no burst.** These shapes have been consumed by crypto and by the AI-company cliché. Using any of them puts DataKru in a category we are explicitly not in.
- **No nodes-and-edges network illustrations.** The default output of an image model asked to draw a data company. Exactly the signal to avoid.
- **No literal eye, lens, or aperture.** We communicate observation through the language of instruments (grids, refraction, offset), not through imagery of the act of seeing itself. Literalism reads as surveillance. Diagrammatic abstraction reads as precision.
- **No symbol floating beside the wordmark in most contexts.** The wordmark is primary. The optics mark is reserved for favicon and app-icon contexts only — it never competes with the wordmark in lockup.

## 3. What we commit to

- **Typography-first identity.** The wordmark carries the brand. The one committed detail is the terminal period in signal rust — a full stop, a data point, a decision reached. It is the only ornament in the mark.
- **Ink and bone.** Near-black with a blue undertone, paired with a warm off-white. The ink is institutional. The bone is humane. Together they place us in the Sierra / Anthropic / warm-modernist tradition, not the Silicon Valley minimalism tradition.
- **Signal rust, used once.** The accent color appears at most once per view — on the wordmark's terminal period, on a single CTA dot, on a single highlight. Its scarcity is what gives it authority. A page with five rust elements would be a page with zero.
- **Institutional restraint in application.** The rules for how the mark is used are as important as the mark itself. See the application rules below. A mark applied with discipline outperforms a better mark applied loosely.
- **Sentence case always.** Never Title Case marketing copy. Never ALL CAPS buttons (except for micro-overlines set in mono). Sentence case is the voice of a confident institution addressing a peer.

## 4. The meaning of the mark

The secondary optics mark — two parallel rays entering an implicit medium, refracting, emerging offset, terminating in rust nodes — is the visual grammar of a physics textbook diagram. It encodes three ideas at once:

- **Observation.** The diagram is how we depict the act of measurement.
- **Refraction.** Raw input enters, is transformed by the medium (DataKru), and emerges structured.
- **Resolution.** The terminal nodes are the observations recorded — data points, not decorations.

The mark does not reference the letter K. It does not reference DataKru directly. It is pure abstract geometry. Its meaning is earned through consistent use, the same way the Nike swoosh and the Chase octagon and the Palantir wordmark earned theirs. A mark that could be any company's is distinctive by the strictness of the system surrounding it.

## 5. Application rules

These are not guidelines. They are rules.

**The wordmark**
- Primary identity in all marketing, product, and corporate contexts.
- Never modify the letterspacing, weight, or proportions.
- The terminal period is part of the mark and is never omitted.
- Minimum size: 80 pixels wide on screen, 24mm wide in print. Below that, use the optics mark.
- Clear space around the mark equals the x-height of the wordmark itself.

**The optics mark**
- Reserved for favicon, app icon, social avatar, and single-square contexts where the wordmark cannot fit.
- Never appears beside the wordmark in the same lockup. The two are either/or, not both.
- At sizes below 32 pixels, the rust terminal nodes should remain visible; do not desaturate to monochrome at small sizes.

**Color**
- Ink is the default foreground in light mode, default background in dark mode.
- Bone is the default background in light mode, default foreground in dark mode.
- Signal rust: **at most one accent hit per viewport.** A viewport is what the user sees on screen at one moment, not the full scrolled page. As the user scrolls, each new section can have its own single accent, because the eye only holds one section at a time.
- **The wordmark's terminal period does not count as an accent hit.** It is a permanent structural part of the logo — part of the brand mark itself, not a styling choice — and is read as "the logo" rather than as decoration. It can sit in the nav indefinitely, and the hero below it is still free to use one accent.
- What *does* count: rust CTAs, rust pill dots, rust highlights, rust underlines, rust numerals. If the hero has a rust eyebrow dot, it does not also have a rust CTA. If it has a rust CTA, the eyebrow goes ink.
- Ash is for dividers, borders, and tertiary text only. Never for headings.
- Never introduce a fifth color. If a new semantic is needed (success, error, warning), find a way to express it without color — through icon, position, or microcopy.

**Typography**
- Display and headings: Inter Tight 500, tight negative tracking.
- Body: Inter 400, neutral tracking, line-height 1.6.
- Numbers, metrics, timestamps, code, and micro-overlines: JetBrains Mono.
- Never set display type in weights below 400 or above 600.
- Never use italic for emphasis in display or body copy. Use weight change or a different color.

**Motion**
- Easings use our custom curve: `cubic-bezier(0.2, 0.8, 0.2, 1)`.
- Durations are 120ms (fast), 200ms (base), 400ms (slow). Never longer on marketing. Never bouncy springs.
- No parallax on the hero. No auto-playing video. No scroll-jacking.

**Photography and illustration**
- If used, illustrations are diagrammatic — line-drawn, ink on bone, no fills, no gradients, no rounded-cartoon style.
- Photography, if used, is landscape format, low-saturation, warm-toned. No stock business photography. No "diverse team around a laptop" imagery.

## 6. Voice

The voice follows the design. 

- Sentence case. Direct. Opinionated. Specific.
- Write the way Stripe and Linear write, not the way enterprise SaaS writes. "Your data, without the enterprise tax" is the correct register. "Empowering enterprises to unlock their data potential" is the register we reject.
- Numbers are concrete. ₹10 lakh, not "expensive." Six tools, not "a suite." 100 businesses, not "many customers."
- Sentences end. Paragraphs breathe. Whitespace is part of the voice.

## 7. The test for every new asset

Before any new mark, color, type choice, layout, or piece of copy ships, ask:

1. **Would Palantir, Anthropic, or Sierra ship this?** If not, why is DataKru shipping it?
2. **Could an AI image model have produced this in three seconds?** If so, it is not distinctive enough.
3. **Would this asset survive being reproduced in grayscale on a letterhead?** If not, the design is over-dependent on color or gradient.
4. **Is there a single reason — not a vibe, a reason — for every element?** Decorative elements without reasoning get cut.

## 8. Evolution

This system is designed to be stable for a decade, not refreshed every season. The most respected brands in the category have not changed their core identity in ten or twenty years. The version history of this document should be boring.

When the system does evolve, evolution follows the same principle: one change at a time, with published rationale, with the old system still working. No wholesale rebrands. No hero renders of a "new era." The brand is the product of consistent use, not of periodic relaunches.

---

*Designed for DataKru. Maintained by the founder until a brand team exists. Questions: aditya.padhi@datakru.com.*
