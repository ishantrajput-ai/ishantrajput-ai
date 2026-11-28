"""Rewrite the README activity section from the user's public GitHub events."""

import json
import os
import re
import sys
import urllib.request
from datetime import datetime

USER = os.environ.get("GH_USER", "ishantrajput-web")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
MAX_LINES = int(os.environ.get("MAX_LINES", "6"))
README = "README.md"
START, END = "<!--START_SECTION:activity-->", "<!--END_SECTION:activity-->"


def fetch_events():
    req = urllib.request.Request(
        f"https://api.github.com/users/{USER}/events/public?per_page=100",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"},
    )
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def link(repo):
    return f"[{repo.split('/', 1)[1] if repo.startswith(USER + '/') else repo}](https://github.com/{repo})"


def describe(ev):
    t, repo, p = ev["type"], ev["repo"]["name"], ev.get("payload", {})
    if repo == f"{USER}/{USER}":
        return None  # skip the profile repo itself
    if t == "PushEvent":
        n = p.get("size") or len(p.get("commits", [])) or 1
        return f"🔨 Pushed {n} commit{'s' if n != 1 else ''} to {link(repo)}"
    if t == "CreateEvent" and p.get("ref_type") == "repository":
        return f"✨ Created repository {link(repo)}"
    if t == "PullRequestEvent":
        pr = p.get("pull_request", {})
        verb = "Merged" if p.get("action") == "closed" and pr.get("merged") else p.get("action", "").capitalize()
        return f"🔀 {verb} PR [#{pr.get('number')}]({pr.get('html_url')}) in {link(repo)}"
    if t == "IssuesEvent":
        iss = p.get("issue", {})
        return f"🐛 {p.get('action', '').capitalize()} issue [#{iss.get('number')}]({iss.get('html_url')}) in {link(repo)}"
    if t == "ReleaseEvent":
        rel = p.get("release", {})
        return f"🚀 Released [{rel.get('tag_name')}]({rel.get('html_url')}) of {link(repo)}"
    if t == "ForkEvent":
        return f"🍴 Forked {link(repo)}"
    if t == "WatchEvent":
        return f"⭐ Starred {link(repo)}"
    return None


def build_lines(events):
    lines, last_key = [], None
    for ev in events:
        text = describe(ev)
        if not text:
            continue
        day = datetime.strptime(ev["created_at"], "%Y-%m-%dT%H:%M:%SZ").strftime("%d %b %Y")
        # collapse consecutive pushes to the same repo on the same day
        key = (ev["type"], ev["repo"]["name"], day)
        if ev["type"] == "PushEvent" and key == last_key:
            prev_n = int(re.search(r"Pushed (\d+)", lines[-1]).group(1))
            n = prev_n + (ev["payload"].get("size") or len(ev["payload"].get("commits", [])) or 1)
            lines[-1] = re.sub(r"Pushed \d+ commits?", f"Pushed {n} commits", lines[-1])
            continue
        last_key = key
        lines.append(f"{len(lines) + 1}. {text} <sub>· {day}</sub>")
        if len(lines) >= MAX_LINES:
            break
    return lines


def main():
    lines = build_lines(fetch_events())
    if not lines:
        print("No activity found; README unchanged.")
        return 0
    text = open(README, encoding="utf-8").read()
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    new = pattern.sub(START + "\n" + "\n".join(lines) + "\n" + END, text)
    if new == text:
        print("Activity unchanged.")
        return 0
    open(README, "w", encoding="utf-8").write(new)
    print("Updated activity:\n" + "\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
