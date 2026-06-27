# UTM and attribution

Base site: `https://datakru.com`

## Templates

Replace `{slug}` with blog slug (e.g. `yaml-pipelines-without-a-lakehouse`).

| Destination | Template |
|-------------|----------|
| Blog | `https://datakru.com/blogs/{slug}?utm_source={source}&utm_medium={medium}&utm_campaign=blog-{slug}` |
| Register | `https://datakru.com/auth/register?utm_source={source}&utm_medium=social&utm_campaign=blog-{slug}` |
| Pricing | `https://datakru.com/pricing?utm_source={source}&utm_medium=social&utm_campaign=architecture-sprint` |

## Standard `source` / `medium` pairs

| Channel | utm_source | utm_medium |
|---------|------------|------------|
| LinkedIn | linkedin | social |
| X | x | social |
| Reddit | reddit | social |
| Beta email | email | newsletter |
| Outbound | email | outbound |

## Optional

- `utm_content=thread` vs `utm_content=single` on X
- `utm_content=carousel` vs `utm_content=text` on LinkedIn

## GA4 review (weekly, 15 min)

1. Acquisition → Traffic acquisition: filter `session source` = linkedin, x, reddit, email.
2. Engagement → Pages: `/blogs/*` for the week’s slug.
3. Conversions / key events: register if configured; else proxy with `/auth/register` landing views.
4. Record in content log: top source for that slug.

## What we do not have yet

- Product analytics events for “activation” in GA4 — until then, pair GA with DB signup dates manually.

See also [../targeting-rules.yaml](../targeting-rules.yaml) `channels` section.
