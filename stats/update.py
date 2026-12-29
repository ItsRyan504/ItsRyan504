"""Draws stats.svg from my GitHub contributions. Python standard library only, no outside stats service.
usage: python stats/update.py <github user>      (GITHUB_TOKEN is used when it is set)"""
import datetime, json, os, pathlib, re, sys, urllib.request

BOT_USERS, COMMISSIONS = "15k+", "50+"        # not on GitHub: change these two by hand

HERE = pathlib.Path(__file__).resolve().parent
UNLIT = ("#262F62", "#333E78")                # paper lantern: edge, middle
LIT = (UNLIT, ("#2C7A55", "#45A066"), ("#4C9C4E", "#74C458"), ("#86BE4E", "#BCE062"), ("#C8DC6A", "#FAFFC4"))
WALL_X, WALL_Y, PITCH = 15, 10, 4
SIGNS = ((11, 55), (71, 30), (106, 33), (144, 30), (179, 50))      # x, width of the five boards
SIGN_Y = 50
LOOP, STAR_AT, SWEEP = 14, 4.5, 2.5           # seconds: one loop, when the star reaches the wall, how long it flies along it
SMALL = {k: v.split() for k, v in {           # 3x5 capitals for the labels
    "A": ".#. #.# ### #.# #.#", "B": "##. #.# ##. #.# ##.", "C": ".## #.. #.. #.. .##", "D": "##. #.# #.# #.# ##.", "E": "### #.. ##. #.. ###",
    "F": "### #.. ##. #.. #..", "G": ".## #.. #.# #.# .##", "H": "#.# #.# ### #.# #.#", "I": "# # # # #", "J": "..# ..# ..# #.# .#.", "K": "#.# #.# ##. #.# #.#",
    "L": "#.. #.. #.. #.. ###", "M": "#...# ##.## #.#.# #...# #...#", "N": "#..# ##.# #.## #..# #..#", "O": ".#. #.# #.# #.# .#.", "P": "##. #.# ##. #.. #..",
    "Q": ".#. #.# #.# ##. .##", "R": "##. #.# ##. #.# #.#", "S": ".## #.. .#. ..# ##.", "T": "### .#. .#. .#. .#.", "U": "#.# #.# #.# #.# ###", "V": "#.# #.# #.# #.# .#.",
    "W": "#...# #...# #.#.# ##.## #...#", "X": "#.# #.# .#. #.# #.#", "Y": "#.# #.# .#. .#. .#.", "Z": "### ..# .#. #.. ###", " ": ".. .. .. .. ..",
    ".": ". . . . #", ",": ".. .. .. .# #.", "/": "..# ..# .#. #.. #.."}.items()}
BIG = {k: v.split() for k, v in {             # 5x9 numbers
    "0": ".###. ##.## ##.## ##.## ##.## ##.## ##.## ##.## .###.", "1": "..##. .###. ####. ..##. ..##. ..##. ..##. ..##. .####", "2": ".###. ##.## ...## ...## ..##. .##.. ##... ##... #####",
    "3": ".###. ##.## ...## ...## ..##. ...## ...## ##.## .###.", "4": "...## ..### .#### ##.## ##.## ##### ...## ...## ...##", "5": "##### ##... ##... ####. ...## ...## ...## ##.## .###.",
    "6": ".###. ##.## ##... ##... ####. ##.## ##.## ##.## .###.", "7": "##### ...## ...## ..##. ..##. ..##. .##.. .##.. .##..", "8": ".###. ##.## ##.## ##.## .###. ##.## ##.## ##.## .###.",
    "9": ".###. ##.## ##.## ##.## .#### ...## ...## ##.## .###.", ",": ".. .. .. .. .. .. .. ## ## .#", "+": "..... ..... ..#.. ..#.. ##### ..#.. ..#.. ..... .....",
    "k": "##... ##... ##... ##.## ####. ###.. ####. ##.## ##.##"}.items()}


def fetch(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0 profile-stats", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def from_api(user, token):
    """official API: [(date, count, level)]"""
    q = "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}"
    out = json.loads(fetch("https://api.github.com/graphql", json.dumps({"query": q, "variables": {"u": user}}).encode(), {"Authorization": "bearer " + token}))
    lv = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    weeks = out["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(d["date"], d["contributionCount"], lv[d["contributionLevel"]]) for w in weeks for d in w["contributionDays"]]


def from_page(html):
    """the public contribution graph on the profile page: same list, no token needed"""
    days = {}
    for td in re.findall(r"<td[^>]*data-date=[^>]*>", html):
        days[re.search(r'\bid="([^"]+)"', td)[1]] = (re.search(r'data-date="([^"]+)"', td)[1], int(re.search(r'data-level="(\d)"', td)[1]))
    n = {i: 0 if c == "No" else int(c.replace(",", "")) for i, c in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contribution', html)}
    return sorted((d, n[i], l) for i, (d, l) in days.items())


def get_days(user):
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        try:
            return from_api(user, token)
        except Exception as e:
            print("API failed, using the public page:", e)
    return from_page(fetch(f"https://github.com/users/{user}/contributions"))


def longest_streak(days):
    best = run = 0
    for _, n, _ in days:
        run = run + 1 if n else 0
        best = max(best, run)
    return best


def width(font, text):
    return sum(len(font[c][0]) + 1 for c in text) - 1


def write(font, text, cx, y, color):
    """pixel text, centred on cx, as one svg path"""
    x, d = round(cx - width(font, text) / 2), ""
    for c in text:
        for j, row in enumerate(font[c]):
            for m in re.finditer("#+", row):
                d += f"M{x + m.start()} {y + j}h{len(m[0])}v1h-{len(m[0])}z"
        x += len(font[c][0]) + 1
    return f'<path fill="{color}" d="{d}"/>'


def when(x):
    """animation delay for something that happens when the star flies past x"""
    return f"animation-delay:{STAR_AT + (x - 12) / 218 * SWEEP - LOOP:.2f}s"


def reels(text, cx, y, color, clip):
    """a number whose digits spin once, like a slot machine, when the star flies past. it always lands on the real number"""
    x, still, out = round(cx - width(BIG, text) / 2), "", ""
    for i, c in enumerate(text):
        if c.isdigit():
            strip = "".join(f'<use href="#d{(int(c) + k) % 10}" y="{k * 12}"/>' for k in range(11))
            out += f'<g transform="translate({x} {y})"><g class="r" style="{when(cx + i * 7)}">{strip}</g></g>'
        else:
            still += f'<use href="#d{ord(c)}" x="{x}" y="{y}"/>'
        x += len(BIG[c][0]) + 1
    return f'<g fill="{color}">{still}<g clip-path="url(#{clip})">{out}</g></g>'


def glyphs():
    """every number shape once, reused by the reels"""
    out = ""
    for c, rows in BIG.items():
        d = "".join(f"M{m.start()} {j}h{len(m[0])}v1h-{len(m[0])}z" for j, row in enumerate(rows) for m in re.finditer("#+", row))
        out += f'<path id="d{c if c.isdigit() else ord(c)}" d="{d}"/>'
    return out


def sparkles(x, w):
    """four little stars around a board when its number lands"""
    d = "".join(f"M{a} {b - 1}h1v1h1v1h-1v1h-1v-1h-1v-1h1z" for a, b in ((x - 1, SIGN_Y + 3), (x + w - 1, SIGN_Y + 1), (x + 3, SIGN_Y + 30), (x + w - 4, SIGN_Y + 28)))
    return f'<path class="k" style="{when(x + w / 2)}" fill="#FFE68A" d="{d}"/>'


def wall(days):
    """one square paper lantern per day, one string per week. they go dark, and light up again when the star flies past"""
    first = datetime.date.fromisoformat(days[0][0])
    off = (first.weekday() + 1) % 7                                    # weeks start on Sunday
    cols, out = {}, []
    for i, (_, _, level) in enumerate(days):
        cols.setdefault((i + off) // 7, []).append(((i + off) % 7, level))
    for c, cells in sorted(cols.items())[-53:]:
        x, d = WALL_X + (c - max(0, max(cols) - 52)) * PITCH, {}
        for row, level in cells:
            y = WALL_Y + row * PITCH
            d[LIT[level][0]] = d.get(LIT[level][0], "") + f"M{x} {y}h3v3h-3z"
            d[LIT[level][1]] = d.get(LIT[level][1], "") + f"M{x} {y}h3v2h-3z"
        out += [f'<path fill="{k}" d="{v}"/>' for k, v in sorted(d.items(), key=lambda q: [q[0] == l[1] for l in LIT].count(True))]
        lit = [WALL_Y + r * PITCH for r, l in cells if l]
        if lit:
            full = "".join(f"M{x} {y}h3v3h-3z" for y in lit)
            top = "".join(f"M{x} {y}h3v2h-3z" for y in lit)
            out.append(f'<g class="o" style="{when(x)}"><path fill="{UNLIT[0]}" d="{full}"/><path fill="{UNLIT[1]}" d="{top}"/></g>')
            out.append(f'<path class="g" style="{when(x)}" fill="#FBFFD0" d="{full}"/>')
    return "".join(out)


def draw(days):
    total, active, streak = sum(n for _, n, _ in days), sum(n > 0 for _, n, _ in days), longest_streak(days)
    boards = ((f"{total:,}", "CONTRIBUTIONS", "PAST YEAR", 1), (str(active), "ACTIVE", "DAYS", 1), (str(streak), "LONGEST", "STREAK", 1),
              (BOT_USERS, "BOT", "USERS", 0), (COMMISSIONS, "COMMISSIONS", "DONE", 0))
    text, defs = "", glyphs()
    for i, ((x, w), (num, a, b, green)) in enumerate(zip(SIGNS, boards)):
        cx = x + w / 2
        defs += f'<clipPath id="b{i}"><path d="M{x + 1} {SIGN_Y + 3}h{w - 2}v11h-{w - 2}z"/></clipPath>'
        text += reels(num, cx, SIGN_Y + 4, "#2F6B45" if green else "#A8483E", f"b{i}") + sparkles(x, w) + write(SMALL, a, cx, SIGN_Y + 16, "#5A3A34") + write(SMALL, b, cx, SIGN_Y + 23, "#5A3A34")
    label = f"{total:,} GitHub contributions in the past year, {active} active days, longest streak {streak} days, {BOT_USERS} bot users, {COMMISSIONS} commissions done"
    svg = (HERE / "template.svg").read_text(encoding="utf-8")
    return svg.replace("{{label}}", label).replace("{{wall}}", wall(days)).replace("{{text}}", text).replace("{{defs}}", defs), label


if __name__ == "__main__":
    days = get_days(sys.argv[1])
    if len(days) < 300:
        sys.exit(f"only {len(days)} days came back, keeping the old picture")
    svg, label = draw(days)
    (HERE.parent / "stats.svg").write_text(svg, encoding="utf-8", newline="\n")
    print(label)
