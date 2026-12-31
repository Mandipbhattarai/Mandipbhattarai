"""Draws the profile cards in assets/ from live GitHub data. Standard library only.

Run: GITHUB_TOKEN=... python scripts/build.py
"""
import collections
import datetime as dt
import json
import math
import os
import pathlib
import textwrap
import urllib.request
from html import escape

USER = "Mandipbhattarai"
ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS = json.loads((ROOT / "scripts/icons.json").read_text())
W = 840
THEMES = {
    "dark": dict(text="#e6edf3", mute="#8b949e", accent="#ff7a45"),
    "light": dict(text="#1f2328", mute="#59636e", accent="#d9480f"),
}
# highlight, base, shadow, engraving
TIERS = {
    "Bronze": ("#f6c9a0", "#c98350", "#7d4522", "#4f2810"),
    "Silver": ("#ffffff", "#b4bfcc", "#717d8c", "#343d49"),
    "Gold": ("#fff0ad", "#e9b62f", "#a06c07", "#5c3b00"),
}
ROLES = ["I build voice agents.", "I build RAG pipelines.", "I build full-stack products."]
# (icon, label, colour); None means "use the theme's text colour", for black logos.
STACK = [
    ("typescript", "TypeScript", "#3178C6"), ("javascript", "JavaScript", "#E5C100"), ("python", "Python", "#3776AB"),
    ("react", "React", "#28B5D9"), ("nextdotjs", "Next.js", None), ("tailwindcss", "Tailwind", "#06B6D4"),
    ("nodedotjs", "Node.js", "#5FA04E"), ("nestjs", "NestJS", "#E0234E"), ("express", "Express", None),
    ("fastapi", "FastAPI", "#009688"), ("postgresql", "PostgreSQL", "#4A7FB5"), ("mongodb", "MongoDB", "#47A248"),
    ("firebase", "Firebase", "#F5820D"), ("supabase", "Supabase", "#3FCF8E"), ("prisma", "Prisma", None),
    ("drizzle", "Drizzle", "#8DB600"), ("docker", "Docker", "#2496ED"), ("amazonwebservices", "AWS", "#FF9900"),
]
QUOTES = [
    ("Simplicity is prerequisite for reliability.", "Edsger W. Dijkstra"),
    ("Talk is cheap. Show me the code.", "Linus Torvalds"),
    ("Programs must be written for people to read, and only incidentally for machines to execute.", "Abelson & Sussman"),
    ("Controlling complexity is the essence of computer programming.", "Brian Kernighan"),
    ("The best way to predict the future is to invent it.", "Alan Kay"),
    ("Make it work, make it right, make it fast.", "Kent Beck"),
    ("Premature optimization is the root of all evil.", "Donald Knuth"),
]


def gql(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql", json.dumps({"query": query}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise SystemExit(f"GitHub API error: {out['errors']}")
    return out["data"]["user"]


def fetch_days(today):
    years = gql(f'{{user(login:"{USER}"){{contributionsCollection{{contributionYears}}}}}}')
    years = years["contributionsCollection"]["contributionYears"]
    parts = " ".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
        "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}" for y in years)
    days = {}
    for year in gql(f'{{user(login:"{USER}"){{{parts}}}}}').values():
        for week in year["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                if d["date"] <= today.isoformat():
                    days[d["date"]] = d["contributionCount"]
    return sorted(days.items())


def longest_run(counts):
    longest = run = 0
    for n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    return longest


def summarise(days):
    counts = [n for _, n in days]
    longest = longest_run(counts)
    past = counts[-365:]  # the medals cover the last 12 months
    tail = counts[:-1] if counts and not counts[-1] else counts  # today isn't over yet
    current = 0
    for n in reversed(tail):
        if not n:
            break
        current += 1
    months, weekdays = collections.Counter(), collections.Counter()
    for d, n in days[-364:]:  # 52 whole weeks, so every weekday gets an equal chance
        date = dt.date.fromisoformat(d)
        months[date.strftime("%B")] += n
        weekdays[date.strftime("%A")] += n
    return dict(total=sum(counts), current=current,
                longest=longest, medals=dict(total=sum(past), longest=longest_run(past),
                                            active=sum(1 for n in past if n), best=max(past, default=0)),
                month=months.most_common(1)[0][0], weekday=weekdays.most_common(1)[0][0], calendar=days[-365:])


def card(name, h, title, body, theme, css=""):
    t = THEMES[theme]
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" role="img"><title>{escape(title)}</title>
<style>
text{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;fill:{t["text"]}}}
.m{{fill:{t["mute"]}}}.in{{animation:in .7s cubic-bezier(.2,.7,.2,1) both}}
@keyframes in{{from{{opacity:0;transform:translateY(10px)}}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
{body}</svg>
'''
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / f"assets/{name}-{theme}.svg").write_text(svg)


def code_window(today, theme):
    """Today's quote as a small editor window, typed out line by line."""
    t, dark = THEMES[theme], theme == "dark"
    bg, bar, edge, string = ("#12161f", "#1a202b", "#2a3240", "#f0c674") if dark else ("#fbfbfc", "#f0f2f5", "#d8dee4", "#8a5a00")
    text, who = QUOTES[today.toordinal() % len(QUOTES)]
    count = len(textwrap.wrap(text, 30))
    # Narrowest width that keeps the line count, so no word is left alone on the last line.
    wrapped = next(w for n in range(12, 31) if len(w := textwrap.wrap(text, n)) == count)
    span = lambda colour, value: f'<tspan style="fill:{colour}">{escape(value)}</tspan>'
    lines = [(0, 15, span(t["accent"], "const") + span(t["text"], " quote ") + span(t["mute"], "= ") + span(string, "`"))]
    lines += [(16, len(l), span(string, l)) for l in wrapped]
    lines += [(0, 2, span(string, "`") + span(t["mute"], ";")), (0, len(who) + 3, span(t["mute"], "// " + who))]
    x, w, h = 530, 309, 30 + 28 + len(lines) * 22
    y = 110 - h / 2
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{bg}" stroke="{edge}"/>'
           f'<path d="M{x + .5} {y + 30}v-20a9.5 9.5 0 0 1 9.5-9.5h{w - 20}a9.5 9.5 0 0 1 9.5 9.5v20z" fill="{bar}"/>']
    out += [f'<circle cx="{x + 22 + i * 15}" cy="{y + 15}" r="4.5" fill="{c}"/>' for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840"))]
    out.append(f'<text class="m c" x="{x + 70}" y="{y + 19.5}" font-size="12">quote.ts</text>')
    start = .5
    for i, (indent, n, code) in enumerate(lines):
        out.append(f'<text class="c t" x="{x + 20 + indent}" y="{y + 60 + i * 22}" font-size="14" '
                   f'style="animation-duration:{n * .035:.2f}s;animation-timing-function:steps({n + 2});animation-delay:{start:.2f}s">{code}</text>')
        start += n * .035 + .08
    end = x + 20 + (len(who) + 3) * 8.43 + 4
    out.append(f'<rect class="k" x="{end:.1f}" y="{y + 48 + (len(lines) - 1) * 22}" width="7" height="15" fill="{t["accent"]}" style="animation-delay:{start:.2f}s"/>')
    return "".join(out)


def header(today, theme):
    css = """.r{opacity:0;animation:r 12s infinite}.r0{opacity:1}
@keyframes r{0%{opacity:0;transform:translateY(12px)}4%,30%{opacity:1;transform:none}33.3%,100%{opacity:0;transform:translateY(-12px)}}
.c{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.t{animation:t 1s both}@keyframes t{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 -60% 0 0)}}
.k{animation:k 1.1s steps(1) infinite both}@keyframes k{0%{opacity:0}50%{opacity:1}}"""
    roles = "".join(f'<text class="r r{i}" x="1" y="138" font-size="26" style="animation-delay:{i * 4}s">{r}</text>'
                    for i, r in enumerate(ROLES))
    body = f'''<text class="in" x="-2" y="92" font-size="57" font-weight="800" letter-spacing="-2">Mandip Bhattarai</text>{roles}
<text class="m" x="1" y="169" font-size="17">Full-stack engineer, Kathmandu</text>{code_window(today, theme)}'''
    card("header", 224, "Mandip Bhattarai, full-stack engineer in Kathmandu", body, theme, css)


def links(theme):
    t = THEMES[theme]
    line = f'fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    icons = {
        "portfolio": (116, f'<g {line}><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20a15 15 0 0 1 0-20"/></g>'),
        "linkedin": (116, f'<path d="{ICONS["linkedin"]}" fill="{t["accent"]}"/>'),
        "email": (92, f'<g {line}><rect x="2" y="4" width="20" height="16" rx="2.5"/><path d="m2.5 7 9.5 6.5L21.5 7"/></g>'),
    }
    names = {"portfolio": "Portfolio", "linkedin": "LinkedIn", "email": "Email"}
    for key, (width, icon) in icons.items():
        (ROOT / f"assets/link-{key}-{theme}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 28" width="{width}" height="28" role="img"><title>{names[key]}</title>'
            f'<g transform="translate(1 3) scale(.92)">{icon}</g><text x="32" y="20" font-size="17" font-weight="600" fill="{t["text"]}" '
            f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">{names[key]}</text></svg>\n')


def tier_for(n, steps):
    """Highest tier whose threshold n reaches; None below bronze."""
    hit = [tier for step, tier in zip(steps, TIERS) if n >= step]
    return hit[-1] if hit else None


def medal(n, tier, i):
    """A coin with a milled edge, laurel and a passing shine, centred on 0,0."""
    ink = TIERS[tier][3]
    edge = " ".join(f"{r * math.cos(a):.1f},{r * math.sin(a):.1f}" for k in range(72)
                    for r, a in [(50 if k % 2 else 47, k * math.pi / 36)])
    leaves = ""
    for k in range(8):
        deg = 104 + k * 17
        for sign in (1, -1):
            a = math.radians(90 + sign * (deg - 90))
            x, y = 66 * math.cos(a), 66 * math.sin(a)
            leaves += (f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{10 - k * .45:.1f}" ry="{4.4 - k * .15:.1f}" '
                       f'transform="rotate({math.degrees(a) + sign * 62:.0f} {x:.1f} {y:.1f})"/>')
    label = f"{n:,}"
    size = {1: 36, 2: 36, 3: 31, 5: 24}.get(len(label), 20)
    return (f'<g fill="url(#{tier})">{leaves}<polygon points="{edge}"/></g>'
            f'<circle r="41" fill="{ink}" opacity=".55"/><circle r="39.5" fill="url(#{tier}f)"/>'
            f'<text y="{size * .36 + 1:.1f}" font-size="{size}" font-weight="800" letter-spacing="-1" text-anchor="middle" style="fill:#fff;opacity:.55">{label}</text>'
            f'<text y="{size * .36:.1f}" font-size="{size}" font-weight="800" letter-spacing="-1" text-anchor="middle" style="fill:{ink}">{label}</text>'
            f'<g clip-path="url(#coin)"><g transform="rotate(24)"><rect class="s" x="-12" y="-70" width="24" height="140" fill="#fff" opacity=".55" style="animation-delay:{i * .35:.2f}s"/></g></g>')


def calendar(days, top, t):
    """GitHub-style grid: one column per week, Sunday first."""
    dates = [(dt.date.fromisoformat(d), n) for d, n in days]
    first = dates[0][0] - dt.timedelta(days=dates[0][0].isoweekday() % 7)
    cols = (dates[-1][0] - first).days // 7 + 1
    left, pitch = 40, (W - 40 + 3) / cols
    size = pitch - 3
    busy = sorted(n for _, n in dates if n)
    cuts = [busy[len(busy) * q // 4] for q in (1, 2, 3)] if busy else []
    out = [f'<text class="m" x="0" y="{top + row * pitch + size - 1:.1f}" font-size="13">{name}</text>'
           for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    weeks = collections.defaultdict(list)
    for date, n in dates:
        weeks[(date - first).days // 7].append((date, n))
    for col, week in weeks.items():
        x = left + col * pitch
        for date, _ in week:
            if date.day == 1 and col < cols - 1:
                out.append(f'<text class="m" x="{x:.1f}" y="{top - 11}" font-size="13">{date.strftime("%b")}</text>')
        cells = ""
        for date, n in week:
            paint = (f'fill="{t["accent"]}" opacity="{(.32, .54, .77, 1)[sum(n >= c for c in cuts)]}"' if n
                     else f'fill="{t["mute"]}" opacity=".16"')
            cells += f'<rect x="{x:.1f}" y="{top + date.isoweekday() % 7 * pitch:.1f}" width="{size:.1f}" height="{size:.1f}" rx="3" {paint}/>'
        out.append(f'<g class="in" style="animation-delay:{col * .015:.2f}s">{cells}</g>')
    return out


def stats(s, theme):
    t = THEMES[theme]
    css = """.s{transform:translateX(-90px);animation:s 5s ease-in-out infinite}@keyframes s{0%,20%{transform:translateX(-90px)}50%,100%{transform:translateX(90px)}}
.p{transform-box:fill-box;transform-origin:center;animation:p .8s cubic-bezier(.2,.8,.2,1) both}@keyframes p{from{opacity:0;transform:scale(.7) rotate(-14deg)}}"""
    out = ['<defs><clipPath id="coin"><circle r="48"/></clipPath>']
    for tier, (hi, mid, lo, _) in TIERS.items():
        out.append(f'<linearGradient id="{tier}" gradientUnits="userSpaceOnUse" x1="-50" y1="-60" x2="50" y2="60"><stop stop-color="{hi}"/><stop offset=".45" stop-color="{mid}"/><stop offset=".75" stop-color="{lo}"/><stop offset="1" stop-color="{mid}"/></linearGradient>'
                   f'<linearGradient id="{tier}f" x1="0" y1="0" x2=".7" y2="1"><stop stop-color="{hi}"/><stop offset="1" stop-color="{mid}"/></linearGradient>')
    out.append("</defs>")
    for i, (v, label) in enumerate(((s["total"], "contributions, all time"), (s["current"], "day streak"),
                                    (s["longest"], "longest streak"))):
        x = i * 265
        out.append(f'<g class="in" style="animation-delay:{i * .08:.2f}s"><text x="{x}" y="50" font-size="46" font-weight="700" letter-spacing="-1.4">{v:,}</text>'
                   f'<text class="m" x="{x + 2}" y="78" font-size="17">{label}</text></g>')
    out.append('<text x="0" y="142" font-size="24" font-weight="700" letter-spacing="-.4">Last 12 months</text>')
    out += calendar(s["calendar"], 186, t)
    for i, (label, v) in enumerate((("Best month", s["month"]), ("Best day", s["weekday"]))):
        x = i * 530
        out.append(f'<g class="in" style="animation-delay:{.3 + i * .1:.1f}s"><text class="m" x="{x + 2}" y="340" font-size="17">{label}</text>'
                   f'<text x="{x - 1}" y="390" font-size="50" font-weight="800" letter-spacing="-2" style="fill:{t["accent"]}">{v}</text></g>')
    m = s["medals"]
    trophies = [(m["total"], (500, 1500, 3000), "contributions"), (m["longest"], (14, 30, 60), "days in a row"),
                (m["active"], (90, 180, 270), "active days"), (m["best"], (10, 25, 50), "in one day")]
    trophies = [((n, tier_for(n, steps)), label) for n, steps, label in trophies if tier_for(n, steps)]
    for i, ((n, tier), label) in enumerate(trophies):
        x = W / len(trophies) * (i + .5)
        out.append(f'<g transform="translate({x:.0f} 512)"><g class="p" style="animation-delay:{.4 + i * .12:.2f}s">{medal(n, tier, i)}</g>'
                   f'<text y="104" font-size="17" font-weight="600" text-anchor="middle">{label}</text></g>')
    card("stats", 638, f'{s["total"]:,} contributions, {s["current"]}-day streak, longest streak {s["longest"]} days, best month {s["month"]}, best day {s["weekday"]}', "\n".join(out), theme, css)


def stack(theme):
    t = THEMES[theme]
    out = []
    for i, (icon, label, colour) in enumerate(STACK):
        x, y = W / 9 * (i % 9 + .5), 24 + (i // 9) * 108
        out.append(f'<g class="in" style="animation-delay:{i * .04:.2f}s">'
                   f'<path transform="translate({x - 21:.1f} {y}) scale(1.75)" d="{ICONS[icon]}" fill="{colour or t["text"]}"/>'
                   f'<text class="m" x="{x:.1f}" y="{y + 68}" font-size="14.5" text-anchor="middle">{label}</text></g>')
    card("stack", 224, "Tech stack: " + ", ".join(s[1] for s in STACK), "\n".join(out), theme)


if __name__ == "__main__":
    today = dt.datetime.now(dt.timezone.utc).date()
    s = summarise(fetch_days(today))
    for theme in THEMES:
        header(today, theme), links(theme), stats(s, theme), stack(theme)
    print({k: v for k, v in s.items() if k != "calendar"})
