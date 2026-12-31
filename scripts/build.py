"""Draws the profile cards in assets/ from live GitHub data. Standard library only.

Run: GITHUB_TOKEN=... python scripts/build.py
"""
import collections
import datetime as dt
import json
import math
import os
import pathlib
import random
import textwrap
import urllib.request
from html import escape

USER = "Mandipbhattarai"
ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS = json.loads((ROOT / "scripts/icons.json").read_text())
W = 840
THEMES = {
    "dark": dict(text="#e6edf3", mute="#8b949e", accent="#5fd68b", water="#6cc4ff"),
    "light": dict(text="#1f2328", mute="#59636e", accent="#15803d", water="#2b95e0"),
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
    past = counts[-365:]  # the medals cover the last 12 months
    months, weekdays = collections.Counter(), collections.Counter()
    for d, n in days[-364:]:  # 52 whole weeks, so every weekday gets an equal chance
        date = dt.date.fromisoformat(d)
        months[date.strftime("%B")] += n
        weekdays[date.strftime("%A")] += n
    return dict(medals=dict(total=sum(past), longest=longest_run(past),
                            active=sum(1 for n in past if n), best=max(past, default=0)),
                month=months.most_common(1)[0], weekday=weekdays.most_common(1)[0], calendar=days[-365:])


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


SHOWN, SLOT = 3, 11  # quotes per loop, and seconds each one gets


def code_window(today, theme):
    """A small editor window that types out this week's quotes in turn, and starts over."""
    t, dark = THEMES[theme], theme == "dark"
    bg, bar, edge, string = ("#12161f", "#1a202b", "#2a3240", "#f0c674") if dark else ("#fbfbfc", "#f0f2f5", "#d8dee4", "#8a5a00")
    span = lambda colour, value: f'<tspan style="fill:{colour}">{escape(value)}</tspan>'
    quotes = []
    for k in range(SHOWN):
        text, who = QUOTES[(today.toordinal() // 7 * SHOWN + k) % len(QUOTES)]
        count = len(textwrap.wrap(text, 30))
        # Narrowest width that keeps the line count, so no word is left alone on the last line.
        wrapped = next(w for n in range(12, 31) if len(w := textwrap.wrap(text, n)) == count)
        quotes.append([(16, len(l), span(string, l)) for l in wrapped]
                      + [(0, 2, span(string, "`") + span(t["mute"], ";")), (0, len(who) + 3, span(t["mute"], "// " + who))])
    x, w, h = 530, 309, 30 + 28 + (1 + max(map(len, quotes))) * 22
    y = 110 - h / 2
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{bg}" stroke="{edge}"/>'
           f'<path d="M{x + .5} {y + 30}v-20a9.5 9.5 0 0 1 9.5-9.5h{w - 20}a9.5 9.5 0 0 1 9.5 9.5v20z" fill="{bar}"/>']
    out += [f'<circle cx="{x + 22 + i * 15}" cy="{y + 15}" r="4.5" fill="{c}"/>' for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840"))]
    out.append(f'<text class="m c" x="{x + 70}" y="{y + 19.5}" font-size="12">quote.ts</text><text class="c" x="{x + 20}" y="{y + 60}" font-size="14">'
               + span(t["accent"], "const") + span(t["text"], " quote ") + span(t["mute"], "= ") + span(string, "`") + "</text>")
    total = SHOWN * SLOT
    pc = lambda seconds: f"{seconds / total * 100:.2f}%"
    css = f".q{{opacity:0;animation:{total}s steps(1) infinite}}.q0{{opacity:1}}.l{{animation:{total}s infinite}}"
    hidden, typed = "clip-path:inset(0 100% 0 0)", "clip-path:inset(0 -60% 0 0)"
    for k, lines in enumerate(quotes):
        clock = k * SLOT + .4
        out.append(f'<g class="q q{k}" style="animation-name:q{k}">')
        css += f"@keyframes q{k}{{0%{{opacity:{int(k == 0)}}}{pc(k * SLOT) + '{opacity:1}' if k else ''}{pc((k + 1) * SLOT - .01)},100%{{opacity:0}}}}"
        for i, (indent, n, code) in enumerate(lines):
            stop = clock + n * .035
            out.append(f'<text class="c l" x="{x + 20 + indent}" y="{y + 82 + i * 22}" font-size="14" style="animation-name:l{k}{i}">{code}</text>')
            css += (f"@keyframes l{k}{i}{{0%{{{hidden}}}{pc(clock)}{{{hidden};animation-timing-function:steps({n + 2})}}"
                    f"{pc(stop)},100%{{{typed}}}}}")
            clock = stop + .08
        end = x + 20 + lines[-1][1] * 8.43 + 4
        out.append(f'<g class="l" style="animation-name:l{k}{len(lines) - 1}"><rect class="k" x="{end:.1f}" y="{y + 70 + (len(lines) - 1) * 22}" '
                   f'width="7" height="15" fill="{t["accent"]}"/></g></g>')
    return "".join(out), css


def header(today, theme):
    css = """.r{opacity:0;animation:r 12s infinite}.r0{opacity:1}
@keyframes r{0%{opacity:0;transform:translateY(12px)}4%,30%{opacity:1;transform:none}33.3%,100%{opacity:0;transform:translateY(-12px)}}
.c{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.k{animation:k 1.1s steps(1) infinite both}@keyframes k{0%{opacity:0}50%{opacity:1}}"""
    roles = "".join(f'<text class="r r{i}" x="1" y="138" font-size="26" style="animation-delay:{i * 4}s">{r}</text>'
                    for i, r in enumerate(ROLES))
    window, motion = code_window(today, theme)
    body = f'''<text class="in" x="-2" y="92" font-size="57" font-weight="800" letter-spacing="-2">Mandip Bhattarai</text>{roles}
<text class="m" x="1" y="169" font-size="17">Full-stack engineer, Kathmandu</text>{window}'''
    card("header", 224, "Mandip Bhattarai, full-stack engineer in Kathmandu", body, theme, css + motion)


def links(theme):
    t = THEMES[theme]
    line = f'fill="none" stroke="{t["text"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    icons = {
        "portfolio": (116, f'<g {line}><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20a15 15 0 0 1 0-20"/></g>'),
        "linkedin": (116, f'<path d="{ICONS["linkedin"]}" fill="{t["text"]}"/>'),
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
    """The last year as a tank: one column per week, Sunday first, with a food pellet per active day."""
    dates = [(dt.date.fromisoformat(d), n) for d, n in days]
    first = dates[0][0] - dt.timedelta(days=dates[0][0].isoweekday() % 7)
    cols = (dates[-1][0] - first).days // 7 + 1
    left, pitch = 40, (W - 40 + 3) / cols
    half = (pitch - 3) / 2
    busy = sorted(n for _, n in dates if n)
    cuts = [busy[len(busy) * q // 4] for q in (1, 2, 3)] if busy else []
    out = [f'<text class="m" x="0" y="{top + row * pitch + 2 * half - 1:.1f}" font-size="13">{name}</text>'
           for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    spots = [(left + (date - first).days // 7 * pitch + half, top + date.isoweekday() % 7 * pitch + half) for date, _ in dates]
    points, eaten = route([spot for spot, (_, n) in zip(spots, dates) if n])
    eaten = iter(eaten)
    meals, dots = [], ""
    for (date, n), (x, y) in zip(dates, spots):
        if date.day == 1 and (date - first).days // 7 < cols - 1:
            out.append(f'<text class="m" x="{x - half:.1f}" y="{top - 13}" font-size="13">{date.strftime("%b")}</text>')
        dots += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.3"/>'
        if n:
            level = sum(n >= c for c in cuts)
            meals.append((next(eaten), f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{(2.7, 3.8, 4.9, 6.1)[level]}" '
                                            f'class="f{level}"'))
    css = [f".swim{{transform:translate(-99px,0);animation:swim {LOOP}s linear infinite}}@keyframes swim{{{swim(points)}}}", FISH_CSS,
           "".join(f".f{k}{{--o:{o};opacity:{o}}}" for k, o in enumerate((.6, .75, .9, 1)))]
    out.append('<defs><radialGradient id="food" cx=".35" cy=".3" r=".8"><stop stop-color="#ffc2cb"/><stop offset=".45" stop-color="#f7798f"/>'
               f'<stop offset="1" stop-color="#d9486a"/></radialGradient></defs><g fill="{t["mute"]}" opacity=".45">{dots}</g>')
    line, rules = trail(points, t["water"])
    css.append(rules)
    out.append(line + '<g class="in" fill="url(#food)">')
    for i, (at, pellet) in enumerate(meals):
        back = DONE + 2 + at * .02
        out.append(f'{pellet} style="animation:e{i} {LOOP}s linear infinite"/>')
        css.append(f"@keyframes e{i}{{0%,{at:.2f}%{{opacity:var(--o)}}{at + .12:.2f}%,{back:.1f}%{{opacity:0}}{back + 1:.1f}%,100%{{opacity:var(--o)}}}}")
    return out + ["</g>", FISH], "\n".join(css)


# A koi wanders the tank: it picks a random pellet nearby, curves towards it, and eats whatever its
# mouth meets on the way. When everything is gone it swims off and the food is topped up.
LOOP, DONE = 68, 92  # seconds per loop; when the fish has left, in % of the loop
SIZE = .74  # scale of the fish
MOUTH = 26 * SIZE  # the mouth is this far ahead of the fish's centre
STEP = 1 / 30  # seconds per simulation step


def wander(food, seed, limit):
    """Simulate one swim. Returns [(seconds, x, y, heading)] and when each pellet is eaten, or None past the limit."""
    rng = random.Random(seed)
    low, high = min(y for _, y in food), max(y for _, y in food)
    x, y, heading, turning, speed, clock = -45.0, (low + high) / 2, 0.0, 0.0, 150.0, 0.0
    left, eaten, path = dict(enumerate(food)), {}, []
    goal, chase = None, 0.0
    angle = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
    while left or -50 < x < W + 50:
        if clock > limit:
            return None
        path.append((clock, x, y, heading))
        mx, my = x + MOUTH * math.cos(heading), y + MOUTH * math.sin(heading)
        for i in [i for i, (fx, fy) in left.items() if math.dist((fx, fy), (mx, my)) < 12]:
            eaten[i] = clock
            del left[i]
        chase += STEP
        if left and (goal not in left or chase > 1.6):
            # Near and ahead is easiest; the random part keeps it from sweeping up in rows.
            goal = min(left, key=lambda i: math.dist(left[i], (mx, my)) + rng.uniform(0, 55)
                       + 38 * abs(angle(math.atan2(left[i][1] - y, left[i][0] - x) - heading)))
            chase = 0.0
        aim = left[goal] if left else (W + 400 if x > W / 2 else -400, (low + high) / 2)
        soon = y + math.sin(heading) * speed * .3
        if soon < low - 6 or soon > high + 6:  # about to hit the glass: turn back
            aim = x + math.copysign(30, math.cos(heading)), (low + high) / 2
        off = angle(math.atan2(aim[1] - y, aim[0] - x) - heading)
        want = max(-5.2, min(5.2, off * 5)) + .5 * math.sin(clock * 2.3)
        turning += (want - turning) * .22
        heading += turning * STEP
        speed += (215 - 24 * abs(turning) - speed) * .08
        x, y, clock = x + speed * math.cos(heading) * STEP, y + speed * math.sin(heading) * STEP, clock + STEP
    path.append((clock, x, y, heading))
    return path, [eaten[i] for i in range(len(food))]


def route(food):
    """The quickest of a few random swims, with times as % of the loop and px swum along the way."""
    best, limit = None, 400
    for seed in range(80):
        swum = wander(food, seed, limit)
        if swum:
            best, limit = swum, swum[0][-1][0]
    path, eaten = best
    scale, far, points = DONE / limit, 0, []
    path = [(clock, round(x, 1), round(y, 1), heading) for clock, x, y, heading in path[:-1:2] + path[-1:]]
    for k, (clock, x, y, heading) in enumerate(path):
        far += math.dist(path[k - 1][1:3], (x, y)) if k else 0
        points.append((clock * scale, far, x, y, heading))
    return points, [e * scale for e in eaten]


def swim(points):
    return "".join(f"{at:.2f}%{',100%' if at == points[-1][0] else ''}{{transform:translate({x:.1f}px,{y:.1f}px) scale({SIZE}) "
                   f"rotate({math.degrees(heading):.0f}deg)}}" for at, _, x, y, heading in points[:-1:2] + points[-1:])


def trail(points, colour):
    """Short pieces of the fish's path. Each appears as the fish passes, then thins and fades out."""
    line = ""
    for k in range(0, len(points) - 1, 3):
        piece = points[k:k + 4]
        d = "M" + "L".join(f"{x} {y}" for _, _, x, y, _ in piece)
        line += f'<path class="t" d="{d}" style="--d:{piece[-1][0] / 100 * LOOP - LOOP:.2f}s"/>'
    css = (f".t{{fill:none;stroke:{colour};stroke-linejoin:round;opacity:0;animation:t {LOOP}s linear infinite;animation-delay:var(--d)}}"
           f"@keyframes t{{0%{{opacity:.85;stroke-width:4}}{160 / LOOP:.2f}%,100%{{opacity:0;stroke-width:1}}}}")
    return line, css


# A koi seen from above, facing right. Three nested body parts bend one after another, so it swims with a wave.
FISH = """<defs><linearGradient id="skin" gradientUnits="userSpaceOnUse" x1="0" y1="-9" x2="0" y2="9"><stop stop-color="#a83a08"/><stop offset=".22" stop-color="#ee6a12"/><stop offset=".5" stop-color="#ffa040"/><stop offset=".78" stop-color="#ee6a12"/><stop offset="1" stop-color="#a83a08"/></linearGradient>
<linearGradient id="pale" gradientUnits="userSpaceOnUse" x1="0" y1="-9" x2="0" y2="9"><stop stop-color="#cdb8a4"/><stop offset=".3" stop-color="#fff6ea"/><stop offset=".7" stop-color="#fff6ea"/><stop offset="1" stop-color="#cdb8a4"/></linearGradient>
<linearGradient id="veil" gradientUnits="userSpaceOnUse" x1="-18" y1="0" x2="-44" y2="0"><stop stop-color="#f27a1c" stop-opacity=".95"/><stop offset="1" stop-color="#ffc48a" stop-opacity=".45"/></linearGradient>
<pattern id="scale" width="3.6" height="3.6" patternUnits="userSpaceOnUse"><path d="M3.6 0A1.8 1.8 0 0 0 3.6 3.6M1.8-1.8A1.8 1.8 0 0 0 1.8 1.8M1.8 1.8A1.8 1.8 0 0 0 1.8 5.4" fill="none" stroke="#7d2a04" stroke-width=".45" opacity=".5"/></pattern></defs>
<g class="swim"><g class="b1">
<g class="b2"><g class="b3"><g class="b4"><path d="M-19-1.6C-26-3-33-9-43-9.5C-39-5-36-2-35 0C-36 2-39 5-43 9.5C-33 9-26 3-19 1.6Z" fill="url(#veil)"/><path d="M-21-.8L-39-7M-21-.4L-37-4M-21 .4L-37 4M-21 .8L-39 7" stroke="#c9550c" stroke-width=".4" opacity=".55"/></g>
<path d="M-6-5.2C-12-4.2-17-2.6-21-1.5L-21 1.5C-17 2.6-12 4.2-6 5.2Q-4 0-6-5.2Z" fill="url(#skin)"/><path d="M-6-5.2C-12-4.2-17-2.6-21-1.5L-21 1.5C-17 2.6-12 4.2-6 5.2Q-4 0-6-5.2Z" fill="url(#scale)"/><path d="M-9-4.7C-13-4-14-3.3-15-2.9C-14 0-15 2-12 4.2L-9 4.7C-11 2-8-2-9-4.7Z" fill="url(#pale)"/></g>
<path d="M-4 5C-8 7-11 9-12 10.5C-8 10.5-3 8.5-1 6.2ZM-4-5C-8-7-11-9-12-10.5C-8-10.5-3-8.5-1-6.2Z" fill="#ffb070" opacity=".75"/>
<path d="M9-7.5C3-7.6-3-6.2-7-5L-7 5C-3 6.2 3 7.6 9 7.5Q11 0 9-7.5Z" fill="url(#skin)"/><path d="M9-7.5C3-7.6-3-6.2-7-5L-7 5C-3 6.2 3 7.6 9 7.5Q11 0 9-7.5Z" fill="url(#scale)"/><path d="M5-1.2C0-2.4-6-1.4-10 0C-6 1.4 0 1.4 5 .8Z" fill="#c9500c" opacity=".8"/></g>
<g class="fl"><path d="M12-6.5C9-11-1-17-5-15.5C-3-11 3-7 7-6Z" fill="#ffb070" opacity=".8"/><path d="M10-7L-3-14.5M9-6.6L0-11.5" stroke="#c9550c" stroke-width=".4" opacity=".6"/></g>
<g class="fr"><path d="M12 6.5C9 11-1 17-5 15.5C-3 11 3 7 7 6Z" fill="#ffb070" opacity=".8"/><path d="M10 7L-3 14.5M9 6.6L0 11.5" stroke="#c9550c" stroke-width=".4" opacity=".6"/></g>
<path d="M7-7.5C14-7.8 21-6 25.5-2.2Q27 0 25.5 2.2C21 6 14 7.8 7 7.5Q9 0 7-7.5Z" fill="url(#skin)"/><path d="M12-7.3C16-7 19-6 21-4.8C19-2 20 2 21 4.8C19 6 16 7 13 7.3C10 4 14-3 12-7.3Z" fill="url(#pale)"/>
<path d="M12.5-6.8Q9.5-4 10-1.5M12.5 6.8Q9.5 4 10 1.5" fill="none" stroke="#8f3206" stroke-width=".7" opacity=".7"/><path d="M25-2Q28-3.5 28.5-5M25 2Q28 3.5 28.5 5" fill="none" stroke="#d9772f" stroke-width=".6" stroke-linecap="round"/>
<ellipse cx="20" cy="-5" rx="1.5" ry="1.1" fill="#15100d"/><ellipse cx="20" cy="5" rx="1.5" ry="1.1" fill="#15100d"/><circle cx="20.4" cy="-5.3" r=".4" fill="#fff"/><circle cx="20.4" cy="4.7" r=".4" fill="#fff"/></g></g>"""
FISH_CSS = """.b1,.b2,.b3,.b4{animation:sway .8s ease-in-out infinite alternate}.b1{--a:3deg}.b2{--a:-7deg;transform-origin:4px 0;animation-delay:-.65s}
.b3{--a:-12deg;transform-origin:-7px 0;animation-delay:-.45s}.b4{--a:-20deg;transform-origin:-20px 0;animation-delay:-.2s}
@keyframes sway{from{transform:rotate(calc(var(--a)*-1))}to{transform:rotate(var(--a))}}
.fl{transform-origin:10px -6px;animation:fl .9s ease-in-out infinite alternate}@keyframes fl{to{transform:rotate(16deg)}}
.fr{transform-origin:10px 6px;animation:fr .9s ease-in-out infinite alternate}@keyframes fr{to{transform:rotate(-16deg)}}"""


def tear_off(text):
    """A 90px tear-off calendar with rings, showing a short word."""
    return ('<defs><linearGradient id="page" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#55b4f0"/><stop offset="1" stop-color="#2f6fd0"/></linearGradient>'
            '<linearGradient id="bar" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#2d6cc8"/><stop offset="1" stop-color="#23509c"/></linearGradient></defs>'
            '<rect y="6" width="90" height="86" rx="9" fill="url(#page)"/><path d="M0 28V15a9 9 0 0 1 9-9h72a9 9 0 0 1 9 9v13z" fill="url(#bar)"/>'
            '<rect x="17" width="8" height="18" rx="4" fill="#7fd0f5"/><rect x="65" width="8" height="18" rx="4" fill="#7fd0f5"/>'
            f'<text x="45" y="72" font-size="34" font-weight="800" letter-spacing="-1" text-anchor="middle" style="fill:#fff">{text}</text>')


def stats(s, theme):
    t = THEMES[theme]
    css = """.s{transform:translateX(-90px);animation:s 5s ease-in-out infinite}@keyframes s{0%,20%{transform:translateX(-90px)}50%,100%{transform:translateX(90px)}}
.p{transform-box:fill-box;transform-origin:center;animation:p .8s cubic-bezier(.2,.8,.2,1) both}@keyframes p{from{opacity:0;transform:scale(.7) rotate(-14deg)}}"""
    out = ['<defs><clipPath id="coin"><circle r="48"/></clipPath>']
    for tier, (hi, mid, lo, _) in TIERS.items():
        out.append(f'<linearGradient id="{tier}" gradientUnits="userSpaceOnUse" x1="-50" y1="-60" x2="50" y2="60"><stop stop-color="{hi}"/><stop offset=".45" stop-color="{mid}"/><stop offset=".75" stop-color="{lo}"/><stop offset="1" stop-color="{mid}"/></linearGradient>'
                   f'<linearGradient id="{tier}f" x1="0" y1="0" x2=".7" y2="1"><stop stop-color="{hi}"/><stop offset="1" stop-color="{mid}"/></linearGradient>')
    out.append("</defs>")
    out.append('<text x="0" y="30" font-size="24" font-weight="700" letter-spacing="-.4">Last 12 months</text>')
    for i, (label, (name, _)) in enumerate((("Best month", s["month"]), ("Best day", s["weekday"]))):
        out.append(f'<g class="in" style="animation-delay:{.2 + i * .1:.1f}s"><g transform="translate({530 + i * 170} 0)"><g transform="scale(.44)">{tear_off(name[:3])}</g>'
                   f'<text class="m" x="50" y="16" font-size="13">{label}</text><text x="50" y="35" font-size="17" font-weight="700" letter-spacing="-.3">{name}</text></g></g>')
    grid, motion = calendar(s["calendar"], 86, t)
    out += grid
    css += motion
    m = s["medals"]
    trophies = [(m["total"], (500, 1500, 3000), "contributions"), (m["longest"], (14, 30, 60), "days in a row"),
                (m["active"], (90, 180, 270), "active days"), (m["best"], (10, 25, 50), "in one day")]
    trophies = [((n, tier_for(n, steps)), label) for n, steps, label in trophies if tier_for(n, steps)]
    for i, ((n, tier), label) in enumerate(trophies):
        x = W / len(trophies) * (i + .5)
        out.append(f'<g transform="translate({x:.0f} 294)"><g class="p" style="animation-delay:{.4 + i * .12:.2f}s">{medal(n, tier, i)}</g>'
                   f'<text y="104" font-size="17" font-weight="600" text-anchor="middle">{label}</text></g>')
    card("stats", 420, f'Last 12 months: {m["total"]:,} contributions, {m["active"]} active days, longest streak {m["longest"]} days, best month {s["month"][0]}, best day {s["weekday"][0]}', "\n".join(out), theme, css)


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
