#!/usr/bin/env python3
"""
Export tweet copy from blog post frontmatter for Buffer/Hypefury/Typefully.

Blog posts in blogs/*.md can include an optional 'tweets' list in frontmatter:

  ---
  title: "My Post"
  slug: my-post
  published_date: "2026-01-15"
  tweets:
    - "Teaser: New post on X – [link in comments]"
    - "Quote: 'Data tools are gatekept by enterprise budgets.'"
    - "Tip: Use RSS + Zapier to auto-tweet new posts."
  ---

Run from project root:
  python export_tweets_from_blogs.py

Output: tweets_for_buffer.yaml (and printed to stdout) for copy-paste into your scheduler.
"""

import os
import sys
from pathlib import Path

try:
    import frontmatter
except ImportError:
    print("Install: pip install python-frontmatter", file=sys.stderr)
    sys.exit(1)

# Project root: script lives in dataengineeringapp/
ROOT = Path(__file__).resolve().parent
BLOGS_DIR = ROOT / "blogs"
OUTPUT_FILE = ROOT / "tweets_for_buffer.yaml"
OUTPUT_JSON = ROOT / "tweets_for_buffer.json"


def main():
    if not BLOGS_DIR.is_dir():
        print(f"No blogs directory at {BLOGS_DIR}", file=sys.stderr)
        sys.exit(1)

    collected = []  # list of { "post": slug/title, "tweets": [...] }

    for path in sorted(BLOGS_DIR.glob("*.md")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                doc = frontmatter.load(f)
        except Exception as e:
            print(f"Skip {path.name}: {e}", file=sys.stderr)
            continue
        meta = doc.metadata
        tweets = meta.get("tweets")
        if not tweets:
            continue
        if isinstance(tweets, str):
            tweets = [tweets]
        slug = meta.get("slug") or path.stem
        title = meta.get("title", slug)
        collected.append({"post": f"{slug} ({title})", "tweets": list(tweets)})

    if not collected:
        print("No 'tweets' frontmatter found in any blogs/*.md. Add a 'tweets' list to frontmatter and run again.")
        return

    # Flatten for simple copy-paste (one list of all tweet strings)
    all_tweets = []
    for item in collected:
        for t in item["tweets"]:
            all_tweets.append({"text": t, "source_post": item["post"]})

    output = {
        "description": "Copy these into Buffer/Hypefury/Typefully. Source post noted for context.",
        "tweets": all_tweets,
    }

    import json
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(all_tweets)} tweet(s) to {OUTPUT_JSON}")

    try:
        import yaml
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            yaml.dump(output, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        print(f"Also wrote {OUTPUT_FILE}")
    except ImportError:
        pass

    print()
    for i, item in enumerate(all_tweets, 1):
        print(f"--- Tweet {i} (from {item['source_post']}) ---")
        print(item["text"])
        print()


if __name__ == "__main__":
    main()
