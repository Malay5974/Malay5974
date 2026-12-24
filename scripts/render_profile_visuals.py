#!/usr/bin/env python3
"""Generate repository-owned SVG assets; Python standard library only."""
import argparse
import json
import os
import textwrap
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree

LOGIN = "Malay5974"
REPOS = {
    "salary-management-system": "Salary Management System",
    "kvrn-analysis": "Wind Decision Intelligence",
    "curated-match-review": "Curated Match Review",
}
BG, BORDER, TEXT, MUTED, TEAL = "#101010", "#404040", "#fafafa", "#b7b7b7", "#f0f0f0"
COLORS = ["#292929", "#525252", "#888888", "#b8b8b8", "#f4f4f4"]
FONT = "system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif"
MOTION = '<style>.still{display:none}@media (prefers-reduced-motion: reduce){.motion{display:none}.still{display:inline}}</style>'


def tag_text(x, y, value, size=16, fill=TEXT, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" '
            f'font-family="{FONT}" text-anchor="{anchor}" {extra}>{escape(str(value))}</text>')


def frame(width, height, title, description, inner):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>'
            f'<rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" rx="16" fill="{BG}" stroke="{BORDER}"/>'
            f'{inner}</svg>\n')


def api_json(url, token=None, data=None):
    headers = {"User-Agent": "Malay5974-profile-visuals", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, headers=headers, data=json.dumps(data).encode() if data is not None else None)
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def fetch_calendar():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GH_TOKEN is required for a live contribution refresh")
    end = datetime.now(timezone.utc)
    start = datetime.combine(end.date() - timedelta(days=364), datetime.min.time(), tzinfo=timezone.utc)
    query = """query($login:String!,$from:DateTime!,$to:DateTime!){
      user(login:$login){contributionsCollection(from:$from,to:$to){
        contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    data = api_json("https://api.github.com/graphql", token, {
        "query": query,
        "variables": {"login": LOGIN, "from": start.isoformat(), "to": end.isoformat()}
    })
    if data.get("errors"):
        raise RuntimeError("GitHub returned GraphQL errors; keeping the previous visuals")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def normalized_days(weeks):
    days = {}
    for week in weeks:
        for item in week["contributionDays"]:
            day = date.fromisoformat(item["date"])
            value = item["contributionCount"]
            if type(value) is not int or value < 0 or day in days:
                raise ValueError("Invalid or duplicate contribution day")
            days[day] = value
    if not days or len(days) > 366:
        raise ValueError("Expected at most one year of contribution days")
    first, last = min(days), max(days)
    if (last-first).days+1 != len(days):
        raise ValueError("Contribution data has missing dates")
    return dict(sorted(days.items()))


def fetch_repositories():
    # Public metadata only: do not send the repository token to these endpoints.
    return {name: api_json(f"https://api.github.com/repos/{LOGIN}/{name}") for name in REPOS}


def validate_repos(repos):
    for name in REPOS:
        repo = repos[name]
        if repo.get("private") is not False or repo.get("full_name") != f"{LOGIN}/{name}":
            raise ValueError(f"Expected public repository {name}")
        for field in ("stargazers_count", "forks_count"):
            if type(repo.get(field)) is not int or repo[field] < 0:
                raise ValueError(f"Invalid public repository statistic: {field}")


def layout_days(days):
    first, last = min(days), max(days)
    sunday = first - timedelta(days=(first.weekday()+1)%7)
    columns = (last-sunday).days//7+1
    grid = {(int((day-sunday).days//7), (day.weekday()+1)%7): (day,count) for day,count in days.items()}
    return columns, grid


def level(count):
    # Fixed thresholds keep the colors comparable between refreshes.
    return 0 if count == 0 else 1 if count <= 3 else 2 if count <= 7 else 3 if count <= 15 else 4


def heading(label, days, demo=False):
    first, last = min(days), max(days)
    label = label + (" — DEMO DATA" if demo else "")
    return (tag_text(28, 32, label, 14, TEAL, 700)
            + tag_text(28, 62, f"{sum(days.values()):,} contributions", 25, TEXT, 700)
            + tag_text(29, 81, f"{first:%d %b %Y} – {last:%d %b %Y}", 13, MUTED))


def legend(x, y):
    out = tag_text(x, y+11, "Daily count", 12, MUTED)
    for i, label in enumerate(("0", "1–3", "4–7", "8–15", "16+")):
        dx = x+83+i*46
        out += f'<rect x="{dx}" y="{y}" width="12" height="12" rx="2" fill="{COLORS[i]}"/>'
        out += tag_text(dx+16,y+10,label,10,MUTED)
    return out


def header():
    lines = ("Full-Stack Software Engineer", "Backend & Cloud Engineering", "AI & Workflow Automation")
    out = ('<defs><linearGradient id="gradient" x1="0" x2="1" y1="0" y2="1">'
           '<stop stop-color="#111111"/><stop offset="1" stop-color="#202020"/></linearGradient>'
           '<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
           '<path d="M32 0H0V32" fill="none" stroke="#d0d0d0" stroke-opacity=".07"/></pattern></defs>'
           '<rect width="1000" height="206" rx="16" fill="url(#gradient)"/>'
           '<rect width="1000" height="206" rx="16" fill="url(#grid)"/>'
           '<circle cx="905" cy="65" r="146" fill="#ffffff" opacity=".055"/>'
           '<circle cx="905" cy="65" r="104" fill="none" stroke="#ffffff" stroke-opacity=".17"/>'
           '<circle cx="905" cy="65" r="74" fill="none" stroke="#ffffff" stroke-opacity=".17"/>'
           '<path d="M851 118L905 42 959 118" stroke="#f0f0f0" stroke-width="3" fill="none" opacity=".7"/>'
           '<rect x="48" y="37" width="44" height="4" rx="2" fill="#f0f0f0"/>'
           + tag_text(48, 96, "Malay Delwadiya", 46, TEXT, 750)
           + tag_text(49, 175, "Building dependable software, end to end.", 16, MUTED)
           + MOTION)
    # Full readable role for reduced motion; animated overlay clips by monospaced character.
    out += '<g class="still">' + tag_text(49,137,lines[0],22,TEAL,600) + '</g>'
    for i, line in enumerate(lines):
        start, end = i/3, (i+1)/3
        n = len(line)
        # Type, hold, then delete; discrete width reveals complete characters.
        times = [0.0]
        widths = [0]
        for j in range(1, n+1):
            times.append(start + 0.126*j/n)
            widths.append(round(13.25*j,2))
        times.append(end-0.07)
        widths.append(round(13.25*n,2))
        for j in range(1, n+1):
            times.append(end-0.07+0.069*j/n)
            widths.append(round(13.25*(n-j),2))
        if times[-1]<1:
            times.append(1.0)
            widths.append(0)
        key_times = ";".join(f"{t:.6f}" for t in times)
        vals = ";".join(str(v) for v in widths)
        out += (f'<clipPath id="typing{i}"><rect x="49" y="108" width="{13.25*n}" height="42">'
                f'<animate attributeName="width" values="{vals}" keyTimes="{key_times}" '
                'dur="18s" calcMode="discrete" repeatCount="indefinite"/></rect></clipPath>')
        # No shared opacity animation is needed: the disjoint clip widths select one role.
        # Non-animated fallback shows first role only; other clip rects start at zero.
        out = out.replace(f'id="typing{i}"><rect x="49" y="108" width="{13.25*n}"',
                          f'id="typing{i}"><rect x="49" y="108" width="{13.25*n if i==0 else 0}"')
        out += (f'<g class="motion" clip-path="url(#typing{i})"><text x="49" y="137" '
                f'fill="{TEAL}" font-size="22" font-weight="600" font-family="ui-monospace,monospace">'
                f'{escape(line)}</text></g>')
    out = '<defs><clipPath id="panel"><rect width="1000" height="206" rx="16"/></clipPath></defs><g clip-path="url(#panel)">' + out + "</g>"
    return frame(1000,206,"Malay Delwadiya","Full-stack software engineer. Animated roles: backend and cloud engineering; AI and workflow automation.",out)


def repository_card(name, repo):
    # Strip newlines, bound description length, escape all user-controlled text.
    desc = " ".join(str(repo.get("description") or "Public source repository").split())
    lines = textwrap.wrap(desc, width=108, break_long_words=True, break_on_hyphens=False)
    if len(lines)>2:
        lines = [lines[0],lines[1][:104]+"…"]
    language = str(repo.get("language") or "Not specified")[:42]
    out = ('<rect x="24" y="25" width="5" height="102" rx="2.5" fill="#f0f0f0"/>'
           + tag_text(43,46,REPOS[name],25,TEXT,700)
           + tag_text(963,42,"PUBLIC REPOSITORY",11,TEAL,700,"end")
           + "".join(tag_text(44,72+i*20,line,15,MUTED) for i,line in enumerate(lines))
           + '<circle cx="50" cy="119" r="5" fill="#f0f0f0"/>'
           + tag_text(63,124,language,13,TEXT,500)
           + tag_text(961,124,f"Stars  {repo['stargazers_count']:,}     ·     Forks  {repo['forks_count']:,}",13,MUTED,500,"end"))
    return frame(1000,146,REPOS[name],f"{desc}; {language}; {repo['stargazers_count']} stars; {repo['forks_count']} forks.",out)


def snake(days, demo=False):
    cols, grid = layout_days(days)
    step = 16
    startx, starty = 45, 107
    path = [(c,r) for c in range(cols) for r in (range(7) if c%2==0 else range(6,-1,-1))]
    positions = [(startx+c*step,starty+r*step) for c,r in path]
    duration = 26
    out = heading("CONTRIBUTION SNAKE",days,demo)+legend(675,30)+MOTION
    overlays = []
    for i,(c,r) in enumerate(path):
        if (c,r) not in grid:
            continue
        day,count = grid[c,r]
        x,y = positions[i]
        rect = f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="{COLORS[level(count)]}"><title>{day}: {count}</title></rect>'
        out += rect
        if count:
            # At the visit time the tile darkens; reset at each animation cycle.
            progress = i/(len(path)-1)
            if i==0:
                # First active tile is eaten immediately.
                anim = '<animate attributeName="fill" values="'+COLORS[0]+';'+COLORS[0]+'" dur="26s" repeatCount="indefinite"/>'
            elif i==len(path)-1:
                # The final cell is visited at the loop boundary.
                continue
            else:
                anim = (f'<animate attributeName="fill" values="{COLORS[level(count)]};{COLORS[0]};{COLORS[0]}" '
                        f'keyTimes="0;{progress:.8f};1" calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/>')
            overlays.append(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="{COLORS[level(count)]}">{anim}</rect>')
    d = "M" + " L".join(f"{x} {y}" for x,y in positions)
    # animateMotion follows equal-length adjacent moves (including row turns).
    out += '<g class="motion">'+"".join(overlays)
    for i,radius in reversed(list(enumerate([5.7,5.0,4.4,3.8,3.1]))):
        out += (f'<circle r="{radius}" fill="{["#ffffff","#fafafa","#f4f4f4","#f0f0f0","#b8b8b8"][i]}" '
                f'opacity="{1-i*.1}" visibility="hidden"><set attributeName="visibility" to="visible" begin="{i*.075:.3f}s" fill="freeze"/><animateMotion path="{d}" dur="{duration}s" '
                f'begin="{i*.075:.3f}s" repeatCount="indefinite" calcMode="paced"/></circle>')
    out += '</g>'
    out += tag_text(28,238,"A visual animation through daily GitHub-visible activity · resets every 26 seconds",12,MUTED)
    return frame(1000,255,"Contribution snake"+(" (demo)" if demo else ""),"Animated snake follows real calendar positions." if not demo else "Illustrative fixture; not actual GitHub activity.",out)


def calendar_3d(days, demo=False):
    cols,grid = layout_days(days)
    out = heading("3D CONTRIBUTION CALENDAR",days,demo)+legend(675,30)
    # Axis: weeks left to right, weekdays back to front. Fixed height bands.
    heights = (1,7,15,26,40)
    for (c,r),(day,count) in sorted(grid.items(),key=lambda item:(item[0][1],item[0][0])):
        x=48+c*16+r*6
        y=141+r*19+c*.4
        h=heights[level(count)]
        top=y-h
        # Front, right and top faces. Tile pitch exceeds face width.
        out += (f'<g><title>{day}: {count} contributions</title>'
                f'<path d="M{x} {top}h10v{h}h-10z" fill="{COLORS[level(count)]}"/>'
                f'<path d="M{x+10} {top}l5 -4v{h}l-5 4z" fill="#222222"/>'
                f'<path d="M{x} {top}l5 -4h10l-5 4z" fill="{COLORS[level(count)]}" stroke="#d4d4d4" stroke-opacity=".21" stroke-width=".5"/></g>')
    seen=set()
    for (c,r),(day,_) in sorted(grid.items()):
        key=(day.year,day.month)
        if day.day == 1 and key not in seen:
            seen.add(key)
            out += tag_text(48+c*16+36,286+c*.4,day.strftime("%b"),11,MUTED)
    out += tag_text(28,329,"Height and color show fixed daily contribution bands · not a historical mirror-commit count",12,MUTED)
    return frame(1000,346,"3D contribution calendar"+(" (demo)" if demo else ""),"Isometric calendar grouped by week and day. Taller blocks represent more GitHub-visible contributions." if not demo else "Illustrative fixture; not actual GitHub activity.",out)


def pending(title):
    return frame(1000,116,title,"Awaiting the first scheduled refresh.",
        tag_text(28,40,title,20,TEXT,700)+tag_text(28,77,"Awaiting the first GitHub Actions refresh · no activity data displayed yet",15,MUTED))


def save(output, files):
    for name,svg in files.items():
        ElementTree.fromstring(svg)  # Validate all assets before writing any.
    output.mkdir(parents=True,exist_ok=True)
    for name,svg in files.items():
        path=output/name
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg,encoding="utf-8")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=Path("assets/profile"))
    args=parser.parse_args()
    days=normalized_days(fetch_calendar())
    repos=fetch_repositories()
    validate_repos(repos)
    files={"header.svg":header(),"contribution-snake.svg":snake(days),"contribution-3d.svg":calendar_3d(days)}
    files.update({f"repo-{name}.svg":repository_card(name,repo) for name,repo in repos.items()})
    save(args.output,files)
    print(f"Validated and rendered {len(files)} assets for {len(days)} contribution days.")


if __name__=="__main__":
    main()
