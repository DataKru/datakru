# Tools and stack (distribution)

Keep the stack minimal until signups justify spend.

## Now (free / low cost)

| Job | Tool | Notes |
|-----|------|--------|
| Blog source | `blogs/*.md` + deploy | Canonical on datakru.com |
| UTM builder | Spreadsheet formula or manual | See [03-utm-and-attribution.md](03-utm-and-attribution.md) |
| LinkedIn schedule | Native scheduler or **Typefully** / **Buffer** free tier | 3 posts queued after Monday blog |
| X schedule | Typefully / Buffer or native | Thread Tue; singles queued |
| Reddit | **Manual only** | No scheduler |
| Attribution | **GA4** (site already has snippet) | Weekly review |
| Content log | Google Sheet or `../content/log.md` | Per-publish checklist |
| ICP / outreach list | Sheet + [../targeting-rules.yaml](../targeting-rules.yaml) | Enterprise separate from distribution |

## Later (when signups > ~10/week)

| Job | Tool |
|-----|------|
| New user alert | n8n / Zapier → Slack |
| Welcome email | Resend / SendGrid |
| Register webhook | Small FastAPI hook → automation |

## Optional automation (allowed)

- Queue LinkedIn/X from same markdown snippet after blog publish
- Generate UTM links from slug in a script reading `targeting-rules.yaml`

## Forbidden

See `targeting-rules.yaml` `automation_forbidden` — includes Reddit cross-post spam, bulk DM, unedited AI posts.

## Repo paths

| Asset | Path |
|-------|------|
| X starter copy | [../content/x-posts-start-thursday.md](../content/x-posts-start-thursday.md) |
| Distribution SOPs | this folder |
| Blog posts | [../../../blogs/](../../../blogs/) |
