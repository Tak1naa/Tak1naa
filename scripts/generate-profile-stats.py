#!/usr/bin/env python3
"""Generate local profile statistics from public repositories and contributions."""
import collections
import datetime as dt
import json
import pathlib
import subprocess
import sys
from xml.sax.saxutils import escape

COLORS = ["#58a6ff", "#3fb950", "#d29922", "#a371f7", "#f778ba", "#8b949e"]


def gh(*args):
    result = subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def render(data, dark):
    bg, fg, muted, border = ("#0d1117", "#e6edf3", "#9da7b3", "#30363d") if dark else (
        "#ffffff", "#1f2328", "#57606a", "#d0d7de")
    months, languages, stars, total, repo_count = data
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="360" viewBox="0 0 800 360" role="img">',
        '<title>GitHub activity and public repository statistics</title>',
        f'<rect x="1" y="1" width="798" height="358" rx="14" fill="{bg}" stroke="{border}"/>',
        '<g font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
    ]

    def label(x, y, value, size=14, color=fg, weight=400, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')

    label(24, 34, "GitHub activity", 22, fg, 700)
    label(776, 32, f"★ {stars:,} stars · {repo_count} public repos", 15, muted, 500, "end")
    label(24, 57, f"{total:,} contributions in the last year", 14, muted)
    peak = max((n for _, n in months), default=1) or 1
    for i, (month, count) in enumerate(months):
        x = 32 + i * 62
        h = max(2, round(70 * count / peak))
        parts.append(f'<rect x="{x}" y="{145-h}" width="39" height="{h}" rx="4" fill="#3fb950"><title>{month}: {count}</title></rect>')
        label(x + 19, 161, month, 10, muted, 400, "middle")
    parts.append(f'<path d="M24 181 H776" stroke="{border}"/>')
    label(24, 211, "Languages", 22, fg, 700)
    label(24, 232, "By bytes in owned public non-fork repositories", 13, muted)
    if not languages:
        label(24, 275, "No language data available", 15, muted)
    else:
        position = 24.0
        for i, (name, share) in enumerate(languages):
            width = 752 * share
            parts.append(f'<rect x="{position:.2f}" y="247" width="{width:.2f}" height="14" fill="{COLORS[i]}"><title>{escape(name)}: {share:.1%}</title></rect>')
            position += width
            x, y = 24 + (i % 3) * 250, 292 + (i // 3) * 30
            parts.append(f'<circle cx="{x+5}" cy="{y-5}" r="5" fill="{COLORS[i]}"/>')
            label(x + 17, y, f"{name}  {share:.1%}", 14)
    parts.extend(["</g>", "</svg>"])
    return "\n".join(parts) + "\n"


def main():
    owner = sys.argv[1]
    repos = [repo for page in gh(f"users/{owner}/repos?type=owner&per_page=100", "--paginate", "--slurp")
             for repo in page if not repo["fork"]]
    counts = collections.Counter()
    for repo in repos:
        counts.update(gh(f"repos/{owner}/{repo['name']}/languages"))
    query = """query($login:String!) { user(login:$login) {
      contributionsCollection { contributionCalendar { totalContributions weeks {
        contributionDays { date contributionCount }
      } } }
    } }"""
    response = gh("graphql", "-f", f"query={query}", "-f", f"login={owner}")
    calendar = response["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    daily = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    monthly = collections.Counter()
    for day in daily:
        monthly[day["date"][:7]] += day["contributionCount"]
    now = dt.datetime.now(dt.timezone.utc)
    months = []
    for offset in range(11, -1, -1):
        index = now.year * 12 + now.month - 1 - offset
        year, month = divmod(index, 12)
        key = f"{year:04}-{month+1:02}"
        months.append((key[2:4] + "/" + key[5:], monthly[key]))
    ranked = counts.most_common()
    if len(ranked) > 5:
        ranked = ranked[:5] + [("Other", sum(n for _, n in ranked[5:]))]
    size = sum(n for _, n in ranked)
    languages = [(name, n / size) for name, n in ranked] if size else []
    data = (months, languages, sum(r["stargazers_count"] for r in repos),
            calendar["totalContributions"], len(repos))
    out = pathlib.Path("profile-3d-contrib")
    out.mkdir(exist_ok=True)
    for dark, theme in [(False, "light"), (True, "dark")]:
        (out / f"profile-stats-{theme}.svg").write_text(render(data, dark), encoding="utf-8")


if __name__ == "__main__":
    main()
