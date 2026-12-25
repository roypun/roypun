#!/usr/bin/env python3
"""Fetch latest posts from roypun.com RSS feed and update README.md."""

from __future__ import annotations

import email.utils
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

FEED_URL = "https://roypun.com/rss.xml"
MAX_POSTS = 5
START_MARKER = "<!-- BLOG-POST-LIST:START -->"
END_MARKER = "<!-- BLOG-POST-LIST:END -->"
README_PATH = pathlib.Path(__file__).resolve().parent.parent / "README.md"


def fetch_feed(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "roy-github-profile-rss-sync/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read()
    except urllib.error.URLError:
        return subprocess.check_output(["curl", "-fsSL", "--max-time", "20", url])


def parse_posts(xml_bytes: bytes, limit: int = MAX_POSTS) -> list[tuple[str, str, str]]:
    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item")
    posts: list[tuple[str, str, str]] = []
    for item in items[:limit]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        if not title or not link:
            continue
        date_str = ""
        if pub_date:
            try:
                dt = email.utils.parsedate_to_datetime(pub_date)
                date_str = dt.strftime("%Y-%m-%d")
            except Exception:
                date_str = ""
        separator = "&" if "?" in link else "?"
        tracked_link = f"{link}{separator}utm_source=github&utm_medium=profile"
        posts.append((title, tracked_link, date_str))
    return posts


def render_markdown(posts: list[tuple[str, str, str]]) -> str:
    lines: list[str] = []
    for title, link, date_str in posts:
        safe_title = title.replace("[", "\\[").replace("]", "\\]")
        if date_str:
            lines.append(f"- [{safe_title}]({link}) ({date_str})")
        else:
            lines.append(f"- [{safe_title}]({link})")
    return "\n".join(lines)


def update_readme(readme_path: pathlib.Path, rendered: str) -> bool:
    content = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError("Blog post markers not found in README.md")
    replacement = f"{START_MARKER}\n{rendered}\n{END_MARKER}"
    updated = pattern.sub(replacement, content, count=1)
    if updated == content:
        return False
    readme_path.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    xml_bytes = fetch_feed(FEED_URL)
    posts = parse_posts(xml_bytes)
    if not posts:
        print("No posts parsed from RSS feed.", file=sys.stderr)
        return 1
    rendered = render_markdown(posts)
    changed = update_readme(README_PATH, rendered)
    print(f"Parsed {len(posts)} posts. README updated: {changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
