#!/usr/bin/env python3
"""Render a self-hosted GitHub contribution card; no third-party widgets."""

import argparse
from datetime import datetime, timedelta, timezone
from html import escape
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

LOGIN = "Malay5974"


def fetch_calendar():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GH_TOKEN or GITHUB_TOKEN is required for a live refresh")
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=364)
    query = """query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) { contributionsCollection(from:$from,to:$to) {
        contributionCalendar { weeks { contributionDays { date contributionCount } } }
      } }
    }"""
    payload = json.dumps({"query": query, "variables": {
        "login": LOGIN, "from": start.isoformat(), "to": end.isoformat(),
    }}).encode()
    request = Request("https://api.github.com/graphql", data=payload,
                      headers={"Authorization": f"Bearer {token}",
                               "Content-Type": "application/json",
                               "User-Agent": "Malay5974-profile-activity"})
    with urlopen(request, timeout=25) as response:
        result = json.load(response)
    if result.get("errors"):
        raise SystemExit("GitHub GraphQL returned an error")
    return result


def render(payload, mirror):
    try:
        weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        days = [day for week in weeks for day in week["contributionDays"]]
        if not days:
            raise ValueError("empty calendar")
        for day in days:
            datetime.strptime(day["date"], "%Y-%m-%d")
            if not isinstance(day["contributionCount"], int) or day["contributionCount"] < 0:
                raise ValueError("invalid contribution count")
    except (KeyError, TypeError, ValueError) as error:
        raise SystemExit(f"Invalid calendar response: {error}") from error
    visible_total = sum(day["contributionCount"] for day in days)
    try:
        monthly = mirror["months"]
        if not isinstance(monthly, dict) or len(monthly) != 12:
            raise ValueError("expected exactly 12 months")
        for month, count in monthly.items():
            datetime.strptime(month, "%Y-%m")
            if not isinstance(count, int) or count < 0:
                raise ValueError("invalid monthly commit count")
    except (KeyError, TypeError, ValueError) as error:
        raise SystemExit(f"Invalid mirror snapshot: {error}") from error
    months = sorted(monthly)
    mirror_total = sum(monthly.values())
    peak = max(monthly.values()) or 1
    bars = []
    for index, key in enumerate(months):
        count = monthly[key]
        label = datetime.strptime(key, "%Y-%m").strftime("%b")
        x = 83 + index * 77
        height = max(9, round(142 * count / peak)) if count else 0
        baseline = 296
        depth = 12
        if count:
            bars.append(
                f'<g><title>{escape(key)}: {count} verified mirror commits</title>'
                f'<path d="M{x} {baseline-height}h42v{height}h-42z" fill="url(#front)"/>'
                f'<path d="M{x+42} {baseline-height}l{depth} -{depth}v{height}l-{depth} {depth}z" fill="#16866e"/>'
                f'<path d="M{x} {baseline-height}l{depth} -{depth}h42l-{depth} {depth}z" fill="#9af1c8"/>'
                f'</g><text x="{x+21}" y="{baseline-height-depth-9}" text-anchor="middle" '
                f'fill="#d4f8e9" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" '
                f'font-size="13" font-weight="600">{count}</text>'
            )
        else:
            bars.append(f'<path d="M{x} {baseline}l{depth} -{depth}h42l-{depth} {depth}z" fill="#35515b"/>')
        bars.append(
            f'<text x="{x+21}" y="{baseline+27}" text-anchor="middle" fill="#acc7ca" '
            f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" '
            f'font-size="12">{label}</text>'
        )
    begin, end = escape(months[0]), escape(months[-1])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" viewBox="0 0 1080 365">
<title id="title">Verified work timeline: {mirror_total} historical mirror commits</title>
<desc id="desc">Three-dimensional monthly chart of verified mirror commits from {begin} through {end}. GitHub currently shows {visible_total} contributions in its own calendar.</desc>
<defs><linearGradient id="front" x2="0" y2="1"><stop stop-color="#68dbac"/><stop offset="1" stop-color="#26aa83"/></linearGradient></defs>
<rect width="1080" height="365" rx="20" fill="#102331"/>
<text x="75" y="40" fill="#75dfbd" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="12" font-weight="700" letter-spacing="2">VERIFIED WORK TIMELINE</text>
<text x="75" y="84" fill="#f4faf9" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="34" font-weight="700">{mirror_total:,} mirrored commits</text>
<text x="75" y="108" fill="#acc7ca" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="13">Original author dates · {begin} to {end}</text>
<text x="1005" y="58" text-anchor="end" fill="#acc7ca" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="13">GitHub-visible: {visible_total}</text>
<path d="M74 296H1010" stroke="#35515b" stroke-width="1"/>
{''.join(bars)}
<text x="75" y="350" fill="#acc7ca" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" font-size="12">Historical activity mirrors · No source code or original commit messages</text>
</svg>\n'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stdin", action="store_true", help="Read GraphQL JSON from stdin for local verification")
    parser.add_argument("--output", default="assets/activity.svg")
    parser.add_argument("--mirror-snapshot", default="assets/mirrored-activity.json")
    args = parser.parse_args()
    payload = json.load(sys.stdin) if args.stdin else fetch_calendar()
    mirror = json.loads(Path(args.mirror_snapshot).read_text())
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    svg = render(payload, mirror)
    if not output.exists() or output.read_text() != svg:
        output.write_text(svg)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
