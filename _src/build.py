"""Builds index.html and <NN-slug>/pocket-book.html from content/*.txt.  Run: python _src/build.py

Content format:
  === slug | Title | Group | lang | one-line description
  +++ slug                             (add more chapters to a subject defined earlier)
  ```run js|ts|java|py|sql ... ```            (complete program: executed, output shown; Java: class Main first)
  * Tile title :: tile text            (top "remember these" tiles)
  @ Chapter name
  # Card title | subtitle
  > hook (the idea in one sentence)
  = key line
  ! warning
  ``` code ```
  ? interview question :: answer
  @@ medium | advanced                 (chapters that follow belong to that level, until +++ or ===)
  - Title :: idea :: key point         (short card)
  % Title | subtitle                   (full-width deep dive; then "> summary", "+ heading", ". point")
"""
import hashlib, html, json, pathlib, re, shutil, sqlite3, subprocess, sys, tempfile

SRC = pathlib.Path(__file__).resolve().parent
ROOT = SRC.parent
CSS = (SRC / "pocket.css").read_text(encoding="utf-8")
DSA_SLUG = "data-structures-algorithms"
ORDER = """programming-fundamentals java data-structures-algorithms javascript typescript angular react
html-css spring-boot spring-security hibernate-jpa microservices database-architecture sql-plsql
system-design software-architecture design-patterns solid-principles architectural-patterns
distributed-systems messaging-event-driven cloud-devops docker-kubernetes ci-cd git testing-automation
performance-engineering application-security genai-rag nodejs redis mongodb postgresql""".split()
COLORS = "#4f46e5 #0d9488 #db2777 #ea580c #7c3aed #0284c7 #16a34a #e11d48 #b45309".split()

KEYWORDS = set("""abstract and as async await begin break by case catch class const constructor continue create
declare def default delete do else elsif end enum exception export extends final finally for from func function
group having if implements import in index insert instanceof interface into join let loop new not null on or
order package private protected public readonly record return returns select set static super switch table then
this throw throws try type typeof update var void when where while with yield true false int long boolean
FROM SELECT WHERE JOIN LEFT INNER GROUP BY ORDER HAVING INSERT INTO UPDATE DELETE CREATE TABLE INDEX ON AS AND OR
NOT NULL BEGIN END IF THEN ELSE LOOP FOR IN IS DECLARE EXCEPTION WHEN WITH OVER PARTITION VALUES SET COMMIT
ROLLBACK PRIMARY KEY REFERENCES PROCEDURE FUNCTION RETURN FETCH CURSOR""".split())
HASH = {"yaml", "shell", "python", "py", "docker", "text"}


def highlight(code, lang):
    comment = r"--[^\n]*" if lang == "sql" else r"#[^\n]*" if lang in HASH else r"//[^\n]*|/\*.*?\*/"
    if lang == "html":
        comment = r"<!--.*?-->|/\*.*?\*/"
    token = re.compile(rf"(?P<c>(?<![:\w])(?:{comment}))|(?P<s>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`[^`]*`)"
                       r"|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<w>\b[A-Za-z_]\w*\b)", re.S)
    out, last = [], 0
    for m in token.finditer(code):
        out.append(html.escape(code[last:m.start()], quote=False))
        kind, text = m.lastgroup, html.escape(m.group(), quote=False)
        if kind == "w":
            kind = "k" if m.group() in KEYWORDS else None
        # one <i> per line so numbered lines stay balanced
        out.append("\n".join(f'<i class="{kind}">{p}</i>' for p in text.split("\n")) if kind else text)
        last = m.end()
    out.append(html.escape(code[last:], quote=False))
    return "".join(f"<span>{line}</span>\n" for line in "".join(out).split("\n")).rstrip("\n")


def inline(text):
    """Escape, then turn `x` into <code>x</code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text, quote=False))


CACHE = SRC / "outputs.json"
OUTPUTS = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
USED = {}


def run_sql(code):
    """Run portable SQL in an in-memory SQLite database and print every result set."""
    db, out, statement = sqlite3.connect(":memory:", isolation_level=None), [], ""
    for line in code.splitlines(True):
        statement += line
        if sqlite3.complete_statement(statement):
            rows = db.execute(statement)
            if rows.description:
                out.append(" | ".join(d[0] for d in rows.description))
                out += [" | ".join("NULL" if v is None else str(v) for v in r) for r in rows] + [""]
            statement = ""
    db.close()
    return "\n".join(out).rstrip()


def run(lang, code, where):
    """Execute an example and return what it printed. Results are cached, so a rebuild needs no tools."""
    key = hashlib.sha1(f"{lang}\n{code}".encode()).hexdigest()
    if key not in OUTPUTS and lang == "sql":
        OUTPUTS[key] = run_sql(code)
    if key not in OUTPUTS:
        with tempfile.TemporaryDirectory() as tmp:
            name = {"js": "main.mjs", "ts": "main.mts", "java": "Main.java", "py": "main.py"}[lang]
            pathlib.Path(tmp, name).write_text(code, encoding="utf-8")
            cmd = {"js": ["node", name], "java": ["java", name], "py": [sys.executable, "-I", "-X", "utf8", name],
                   "ts": ["node", "--experimental-strip-types", "--no-warnings", name]}[lang]
            done = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, encoding="utf-8", timeout=60)
            if done.returncode:
                raise SystemExit(f"{where}: example failed\n{done.stderr}")
            OUTPUTS[key] = done.stdout.rstrip()
    USED[key] = OUTPUTS[key]
    return USED[key]


def parse():
    subjects, s, card, code, level = {}, None, None, None, ""
    for path in sorted((SRC / "content").glob("*.txt")):
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if code is not None:
                if line.startswith("```"):
                    card["code"], code = "\n".join(code), None
                    if card.get("run"):
                        card["out"] = run(card["run"], card["code"], f"{path.name}:{no}")
                else:
                    code.append(line)
                continue
            mark, _, rest = line.partition(" ")
            rest = rest.strip()
            if not line.strip():
                continue
            elif mark == "===":
                slug, title, group, lang, desc = [p.strip() for p in rest.split("|")]
                level = ""
                s = subjects[slug] = dict(slug=slug, title=title, group=group, lang=lang, desc=desc,
                                          tiles=[], chapters=[], qa=[], levels={})
            elif mark == "+++":
                s, level = subjects[rest], ""
            elif mark == "@@":
                level = rest.capitalize()
            elif mark == "%":
                title, _, sub = rest.partition(" | ")
                card = dict(title=title, sub=sub, parts=[])
                s["chapters"][-1][1].append(card)
            elif mark == "+":
                card["parts"].append((rest, []))
            elif mark == ".":
                card["parts"][-1][1].append(rest)
            elif mark == "-":
                title, hook, key = rest.split(" :: ")
                card = dict(title=title, hook=hook, key=key)
                s["chapters"][-1][1].append(card)
            elif mark == "*":
                s["tiles"].append(rest.split(" :: ", 1))
            elif mark == "@":
                s["chapters"].append((rest, []))
                if level:
                    s["levels"][rest] = level
            elif mark == "#":
                title, _, sub = rest.partition(" | ")
                card = dict(title=title, sub=sub)
                s["chapters"][-1][1].append(card)
            elif mark in (">", "=", "!"):
                card[{">": "hook", "=": "key", "!": "warn"}[mark]] = rest
            elif line.startswith("```"):
                code = []
                if line.startswith("```run"):
                    card["run"] = card["lang"] = line.split()[1]
            elif mark == "?":
                s["qa"].append(rest.split(" :: ", 1))
            else:
                raise SystemExit(f"{path.name}:{no}: cannot read: {line}")
    return subjects


ICONS = """<svg style="display:none">
<symbol id="i-book" viewBox="0 0 24 24"><path d="M3 5h6a3 3 0 0 1 3 3v12a3 3 0 0 0-3-2H3zM21 5h-6a3 3 0 0 0-3 3v12a3 3 0 0 1 3-2h6z"/></symbol>
<symbol id="i-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></symbol>
<symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5"/></symbol>
<symbol id="i-moon" viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></symbol>
<symbol id="i-mark" viewBox="0 0 24 24"><path d="M6 3h12v18l-6-4-6 4z"/></symbol>
<symbol id="i-check" viewBox="0 0 24 24"><path d="M5 13l4 4L19 7"/></symbol>
<symbol id="i-bulb" viewBox="0 0 24 24"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/></symbol>
<symbol id="i-copy" viewBox="0 0 24 24"><path d="M9 9h11v11H9zM5 15H4V4h11v1"/></symbol>
<symbol id="i-expand" viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/></symbol>
<symbol id="i-menu" viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h16"/></symbol>
</svg>"""


def icon(name):
    return f'<svg aria-hidden="true"><use href="#i-{name}"/></svg>'


THEME = f"""<div class="theme" role="group" aria-label="Colour theme">
<button type="button" data-mode="light" aria-label="Light theme">{icon("sun")}</button>
<button type="button" data-mode="dark" aria-label="Dark theme">{icon("moon")}</button></div>"""


def page(title, body, script, extra_css=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{CSS}{extra_css}</style>
</head>
<body data-look="studio" data-mode="light">
{ICONS}
{body}
<script>{script}</script>
</body>
</html>
"""


LEVELS = ["", "Medium", "Advanced", "Architect"]
LEVEL_CSS = (".card.deep{grid-column:1/-1;padding:14px}.deep h3{font-size:16px}.deep .hook{font-size:14px}"
    ".parts{columns:340px;column-gap:22px;margin:8px 0;font-size:13px;line-height:1.5}.parts section{break-inside:avoid;margin-bottom:8px}"
    ".parts h4{margin:0 0 3px;color:var(--blue);font-size:13px}.parts ul{margin:0;padding-left:18px}.parts li{margin-bottom:3px}"
    "body[data-look=list] .card.deep{display:block}body[data-look=list] .deep .secret{display:block}"
    "body[data-look=flash] .card.deep:not(.open) .parts{display:none}body[data-look=flash] .deep .secret{text-align:left}"
    ".side li.level{margin:12px 4px 5px;padding-top:9px;border-top:2px solid var(--line);color:var(--blue);font-weight:800;font-size:11px;letter-spacing:.08em;text-transform:uppercase}"
    ".levelhead{margin:30px 0 -6px;padding-top:12px;border-top:2px solid var(--line);color:var(--blue);font-weight:800;font-size:15px;letter-spacing:.08em;text-transform:uppercase}")


def menu(slug):
    return '<a href="cheatsheet.html">Cheat Sheet</a><a href="../index.html">All subjects</a>'


def read_sheets():
    sheets = {}
    for line in (SRC / "cheatsheet.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("== "):
            rows = sheets[line[3:].strip()] = []
        elif line.strip():
            rows.append(line.split(" :: ", 1))
    missing = set(ORDER) ^ set(sheets)
    if missing:
        raise SystemExit(f"cheatsheet.txt does not match the subjects: {sorted(missing)}")
    return sheets


def box(heading, rows, color, anchor=""):
    """One boxed list. rows are (term, answer) pairs already turned into HTML."""
    items = "".join(f"<div><dt>{t}</dt><dd>{d}</dd></div>" for t, d in rows)
    return f'<section class="sheet" id="{anchor}" style="--a:{color}"><h2>{heading}</h2><dl>{items}</dl></section>'


SHEET_CSS = ("main{margin-left:0}.jump{display:flex;flex-wrap:wrap;gap:6px;padding:12px 0}"
    ".jump a{padding:2px 10px;border:1px solid var(--a);border-radius:999px;background:var(--page);color:var(--ink);font-weight:600;font-size:12px}"
    ".sheets{columns:330px;column-gap:12px}.sheet{break-inside:avoid;margin:0 0 12px;border:1px solid var(--line);border-top:4px solid var(--a);border-radius:10px;background:var(--page);padding:8px 10px}"
    ".sheet h2{margin:0 0 6px;padding:0 0 5px;font-size:14px}.sheet h2::after{display:none}.sheet h2 a{color:var(--ink)}"
    "dl{margin:0}dl div{display:grid;grid-template-columns:34% 1fr;gap:8px;padding:3px 0;border-top:1px solid var(--line)}"
    "dt{font-weight:700;overflow-wrap:anywhere}dd{margin:0;overflow-wrap:anywhere}dd code,dt code{color:var(--blue)}"
    "body.hide dd{filter:blur(5px);cursor:pointer;user-select:none}body.hide dd.show{filter:none}"
    "@media print{@page{size:A4;margin:8mm}.jump{display:none}.sheets{columns:3}body,.sheet{font-size:8.5px}body.hide dd{filter:none}}")


def sheet_page(path, title, brand, home, nav, lead):
    body = f"""<header class="bar"><a class="brand" href="{home}"><span class="logo">{icon("book")}</span><span>{brand}</span></a>
<nav class="mainnav" aria-label="Main">{nav}</nav>
<span class="break"></span><label class="search">{icon("search")}<input type="search" id="q" placeholder="Recall anything..." aria-label="Search the cheat sheet"><kbd>/</kbd></label>
<button type="button" class="tool" id="hide" aria-pressed="false" title="Hide answers; tap a line to reveal it">Self test</button>
<button type="button" class="tool" onclick="print()">Print</button>{THEME}</header>
<main>{lead}<p id="none" class="hidden">Nothing matches.</p></main>
<a class="up" href="#" aria-label="Back to top">&#8593;</a>"""
    path.write_text(page(title, body, (SRC / "sheet.js").read_text(encoding="utf-8"), SHEET_CSS), encoding="utf-8")


def dsa_recall(text):
    """Chapter -> (title, hint) pairs read from the existing DSA pocket book."""
    chapters = []
    for section in re.split(r'<section class="chapter', text)[1:]:
        name = re.sub(r"<[^>]+>", "", re.search(r"<h2[^>]*>(.*?)</h2>", section, re.S).group(1)).strip()
        rows = []
        for card in section.split('<article class="card"')[1:]:
            title = re.search(r"<h3>(.*?)(?:<small|</h3>)", card, re.S)
            hint = re.search(r'<p class="hook">.*?<span>(.*?)</span></p>', card, re.S)
            if title and hint:
                rows.append((title.group(1), hint.group(1)))
        if rows:
            chapters.append((name, rows))
    return chapters


def cheatsheets(titles, recall):
    """A cheat sheet in every subject folder, plus one page with the key points of all subjects."""
    sheets = read_sheets()
    boxes, jump = [], []
    for number, slug in enumerate(ORDER, 1):
        color = COLORS[(number - 1) % len(COLORS)]
        title = html.escape(titles[slug])
        folder = f"{number:02d}-{slug}"
        points = [(inline(t), inline(d)) for t, d in sheets[slug]]
        jump.append(f'<a href="#{slug}" style="--a:{color}">{title}</a>')
        boxes.append(box(f'<a href="{folder}/cheatsheet.html">{number}. {title}</a>', points, color, slug))
        own = [box("Must recall", points, color)]
        own += [box(html.escape(html.unescape(name)), rows, COLORS[i % len(COLORS)]) for i, (name, rows) in enumerate(recall[slug])]
        sheet_page(ROOT / folder / "cheatsheet.html", f"{titles[slug]} Cheat Sheet", f"{title} Cheat Sheet", "../index.html",
                   '<a href="cheatsheet.html" class="active" aria-current="page">Cheat Sheet</a><a href="pocket-book.html">Pocket Book</a>'
                   '<a href="../index.html">All subjects</a>', f'<div class="sheets" style="padding-top:12px">{"".join(own)}</div>')
    sheet_page(ROOT / "cheatsheet.html", "Cheat Sheet", "Pocket Guides", "index.html",
               '<a href="cheatsheet.html" class="active" aria-current="page">Cheat Sheet</a><a href="index.html">All subjects</a>',
               f'<nav class="jump" aria-label="Subjects">{"".join(jump)}</nav><div class="sheets">{"".join(boxes)}</div>')


def card_html(no, key, c):
    wide = " deep" if c.get("parts") else ""
    out = [f'<article class="card{wide}" data-key="{html.escape(key)}"><header><span class="no">{no}</span>'
           f'<h3>{inline(c["title"])}<small>{inline(c.get("sub", ""))}</small></h3>'
           f'<button class="ib mark" type="button" aria-label="Bookmark" title="Bookmark" aria-pressed="false">{icon("mark")}</button>'
           f'<button class="got" type="button" aria-pressed="false">{icon("check")}Got it</button></header><div class="secret">']
    if c.get("hook"):
        out.append(f'<p class="hook">{icon("bulb")}<span>{inline(c["hook"])}</span></p>')
    if c.get("key"):
        out.append(f'<p class="keyline">{inline(c["key"])}</p>')
    if c.get("warn"):
        out.append(f'<p class="warn">{inline(c["warn"])}</p>')
    if c.get("parts"):
        out.append('<div class="parts">' + "".join(
            f'<section><h4>{inline(h)}</h4><ul>{"".join(f"<li>{inline(b)}</li>" for b in items)}</ul></section>'
            for h, items in c["parts"]) + "</div>")
    if c.get("code"):
        out.append(f'<div class="code"><button class="ib copy" type="button" aria-label="Copy code" title="Copy code">{icon("copy")}</button>'
                   f'<pre class="ln">{highlight(c["code"], c["lang"])}</pre>'
                   f'<div class="mainbar"><details><summary></summary></details><button class="ib expand" type="button" aria-label="Open full screen" title="Open full screen">{icon("expand")}</button></div></div>')
    if c.get("out"):
        out.append(f'<details class="outp"><summary>Output</summary><pre>{html.escape(c["out"], quote=False)}</pre></details>')
    out.append('</div><button class="reveal" type="button">Show answer</button></article>')
    return "".join(out)


def book(s, number):
    chapters = list(s["chapters"])
    if s["qa"]:
        chapters.append(("Interview quick-fire", [dict(title=q, hook=a) for q, a in s["qa"]]))
    chapters.sort(key=lambda ch: LEVELS.index(s["levels"].get(ch[0], "")))
    toc, sections, no, current = [], [], 0, ""
    for i, (name, cards) in enumerate(chapters, 1):
        color = COLORS[(i - 1) % len(COLORS)]
        divider = ""
        if s["levels"].get(name, "") != current:
            current = s["levels"][name]
            toc.append(f'<li class="level">{current}</li>')
            divider = f'<div class="levelhead">{current}</div>'
        toc.append(f'<li style="--a:{color}"><a href="#ch{i}"><span class="idx">{i}</span><span class="name">{inline(name)}</span><span class="count">{len(cards)}</span></a></li>')
        cells = []
        for c in cards:
            no += 1
            c.setdefault("lang", s["lang"])
            cells.append(card_html(no, f'{name}/{c["title"]}', c))
        sections.append(f'<section class="chapter" id="ch{i}" style="--a:{color}">{divider}<h2>{icon("book")}{inline(name)}</h2><div class="grid">{"".join(cells)}</div></section>')
    tiles = "".join(f'<div class="pat" style="--a:{COLORS[i % len(COLORS)]}"><h4>{inline(t)}</h4><p>{inline(d)}</p></div>'
                    for i, (t, d) in enumerate(s["tiles"]))
    title = html.escape(s["title"])
    body = f"""<header class="bar">
<button type="button" class="tool" id="menu" aria-label="Show or hide chapters">{icon("menu")}</button>
<a class="brand" href="../index.html"><span class="logo">{icon("book")}</span><span>{title}</span></a>
<nav class="mainnav" aria-label="Main">{menu(s["slug"])}</nav>
<span class="break"></span>
<label class="search">{icon("search")}<input type="search" id="q" placeholder="Search this pocket book..." aria-label="Search"><kbd>/</kbd></label>
{THEME}
<select class="tool" id="look" aria-label="Card template"><option value="studio">Look: Studio</option><option value="flash">Look: Flashcards</option><option value="list">Look: List</option></select>
<button type="button" class="tool" id="recall" aria-pressed="false">Recall mode</button>
<button type="button" class="tool" id="nocode" aria-pressed="false">Hints only</button>
<button type="button" class="tool" id="tall" aria-pressed="false">Full code</button>
<button type="button" class="tool" onclick="print()">Print</button>
<button type="button" class="tool" id="saved" aria-pressed="false" title="Show only bookmarks">{icon("mark")}<span id="savedN">0</span></button>
<button type="button" class="tool" id="todo" aria-pressed="false" title="Hide the ones you know">{icon("check")}<span id="score"></span></button>
</header>
<nav class="side" aria-label="Chapters"><ol>{"".join(toc)}</ol></nav>
<main id="top">
<div class="cover"><div class="hero"><h1><span class="logo">{icon("book")}</span><span>{title} <em>Pocket Book</em></span></h1>
<p>{inline(s["desc"])}</p></div>
<div class="title">Remember these first</div><div class="patterns">{tiles}</div></div>
{"".join(sections)}
<p id="none" class="hidden">Nothing matches.</p>
</main>
<a class="up" href="#top" aria-label="Back to top">&#8593;</a>
<dialog id="viewer"><div class="vhead"><h3 id="vtitle"></h3>
<button type="button" class="tool" id="vprev">&#8249; Prev</button><button type="button" class="tool" id="vnext">Next &#8250;</button>
<button type="button" class="tool" id="vcopy">Copy</button><button type="button" class="tool" id="vclose" aria-label="Close">&#10005;</button></div>
<div class="pane"><pre class="ln" id="vcode"></pre></div></dialog>"""
    script = f'var SLUG="{s["slug"]}";' + (SRC / "book.js").read_text(encoding="utf-8")
    out = ROOT / f'{number:02d}-{s["slug"]}'
    out.mkdir(exist_ok=True)
    extra = (".mainbar{justify-content:flex-end;margin-top:2px;border:0;background:none}.mainbar details{display:none}.outp summary{margin:2px 0;font-weight:600;color:var(--blue)}"
             "body.nocode .card:not(.open) .outp,body[data-look=flash] .outp,body[data-look=list] .outp{display:none}")
    (out / "pocket-book.html").write_text(page(f'{s["title"]} Pocket Book', body, script, extra + LEVEL_CSS), encoding="utf-8")
    return no


def build_dsa(number, extra):
    """Copy the existing DSA pocket book and point its links back to the subject index."""
    out = ROOT / f"{number:02d}-{DSA_SLUG}" / "pocket-book.html"
    out.parent.mkdir(exist_ok=True)
    source = ROOT.parent.parent / "DATASTRUCTURES" / "pocket-book.html"
    if source.exists():
        text = source.read_text(encoding="utf-8")
        # keep the book's own view switchers (they have ids its script needs), drop links to the old portal
        nav = re.search(r'<nav class="mainnav".*?</nav>', text, re.S)
        own = "".join(re.findall(r'<a [^>]*\bid="[^"]+"[^>]*>.*?</a>', nav.group(), re.S))
        text = text[:nav.start()] + f'<nav class="mainnav" aria-label="Main">{own}{menu(DSA_SLUG)}</nav>' + text[nav.end():]
        text = text.replace('class="brand" href="index.html"', 'class="brand" href="../index.html"')
        out.write_text(add_dsa_levels(text, extra), encoding="utf-8")
    elif not out.exists():
        raise SystemExit(f"DSA pocket book not found: {source}")
    return out.read_text(encoding="utf-8").count('<article class="card"')


def add_dsa_levels(text, s):
    """Append the Medium and Advanced chapters after the existing DSA chapters."""
    total = text.count('<article class="card"')
    start = len(re.findall(r'<section class="chapter', text))
    toc, sections, current, no = [], [], "", total
    for i, (name, cards) in enumerate(sorted(s["chapters"], key=lambda ch: LEVELS.index(s["levels"][ch[0]])), start + 1):
        color = COLORS[(i - 1) % len(COLORS)]
        divider = ""
        if s["levels"][name] != current:
            current = s["levels"][name]
            toc.append(f'<li class="level">{current}</li>')
            divider = f'<div class="levelhead">{current}</div>'
        toc.append(f'<li style="--a:{color}"><a href="#ch{i}"><span class="idx">{i}</span><span class="name">{inline(name)}</span><span class="count">{len(cards)}</span></a></li>')
        cells = []
        for c in cards:
            no += 1
            code = highlight(c["code"], "java")
            out = f'<p class="keyline">Output: <code>{html.escape(c["out"]).replace(chr(10), "<br>")}</code></p>' if c.get("out") else ""
            parts = "".join(f'<section><h4>{inline(h)}</h4><ul>{"".join(f"<li>{inline(b)}</li>" for b in items)}</ul></section>'
                            for h, items in c.get("parts", []))
            wide, parts, key_line = (" deep", f'<div class="parts">{parts}</div>', "") if parts else ("", "", f'<p class="keyline">{inline(c["key"])}</p>')
            cells.append(
                f'<article class="card{wide}" data-key="{html.escape(name + "/" + c["title"])}"><header><span class="no">{no}</span>'
                f'<h3>{inline(c["title"])}<small>{inline(c.get("sub", ""))}</small></h3>'
                '<button class="ib view" type="button" title="View question and code" aria-label="View question and code"><svg><use href="#i-eye"/></svg></button>'
                '<button class="ib mark" type="button" title="Bookmark" aria-label="Bookmark" aria-pressed="false"><svg><use href="#i-mark"/></svg></button>'
                '<button class="got" type="button" aria-pressed="false"><svg><use href="#i-check"/></svg>Got it</button></header><div class="secret">'
                f'<p class="hook"><svg><use href="#i-bulb"/></svg><span>{inline(c["hook"])}</span></p>{key_line}{parts}'
                '<div class="code"><button class="ib copy" type="button" title="Copy" aria-label="Copy"><svg><use href="#i-copy"/></svg></button>'
                f'<pre class="ln">{code}</pre></div>{out}<template class="src">{code}</template>'
                '<template class="js"><span>// This problem is shown in Java only.</span></template>'
                f'<template class="q"><p class="stmt">{inline(c["hook"])}</p></template></div>'
                '<button class="reveal" type="button">Show answer</button></article>')
        sections.append(f'<section class="chapter" id="ch{i}" style="--a:{color}">{divider}<h2><svg><use href="#i-book"/></svg>{inline(name)}</h2><div class="grid">{"".join(cells)}</div></section>')
    side = re.search(r'<nav class="side".*?</nav>', text, re.S)
    head, tail = side.group().rsplit("</ol>", 1)
    text = text[:side.start()] + head + "".join(toc) + "</ol>" + tail + text[side.end():]
    text = text.replace('<p id="none"', "".join(sections) + '<p id="none"', 1)
    return text.replace("</style>", LEVEL_CSS + "</style>", 1)


def build():
    subjects = parse()
    groups, total, titles, recall = {}, 0, {}, {}
    for number, slug in enumerate(ORDER, 1):
        if slug == DSA_SLUG:
            count, key = build_dsa(number, subjects[slug]), "dsa-pocket-got"
            recall[slug] = dsa_recall((ROOT / f"{number:02d}-{slug}" / "pocket-book.html").read_text(encoding="utf-8"))
            title, group, desc = "Data Structures and Algorithms", "Foundations", "Recursion, linked lists, stacks, queues, trees, searching and sorting in Java."
        else:
            s = subjects[slug]
            count, key = book(s, number), f"pocket-{slug}-got"
            recall[slug] = [(name, [(inline(c["title"]), inline(c.get("hook", ""))) for c in cards]) for name, cards in sorted(((f'{s["levels"][n]}: {n}' if n in s["levels"] else n, c) for n, c in s["chapters"]),
                                                  key=lambda ch: LEVELS.index(ch[0].split(":")[0]) if ch[0].split(":")[0] in LEVELS else 0)]
            title, group, desc = s["title"], s["group"], s["desc"]
        total += count
        titles[slug] = title
        groups.setdefault(group, []).append(
            f'<a class="card subject" href="{number:02d}-{slug}/pocket-book.html" data-got="{key}" data-total="{count}" style="--a:{COLORS[(number - 1) % len(COLORS)]}">'
            f'<header><span class="no">{number}</span><h3>{html.escape(title)}<small>{count} cards</small></h3></header>'
            f'<p>{inline(desc)}</p><div class="meter"><i></i></div><small class="done-text"></small></a>')
    sections = "".join(f'<section class="chapter"><h2>{icon("book")}{g}</h2><div class="grid">{"".join(c)}</div></section>' for g, c in groups.items())
    body = f"""<header class="bar"><a class="brand" href="index.html"><span class="logo">{icon("book")}</span><span>Pocket Guides</span></a>
<nav class="mainnav" aria-label="Main"><a href="cheatsheet.html">Cheat Sheet</a></nav>
<label class="search">{icon("search")}<input type="search" id="q" placeholder="Search subjects..." aria-label="Search subjects"><kbd>/</kbd></label>{THEME}</header>
<main><div class="hero"><h1><span class="logo">{icon("book")}</span><span>All <em>Pocket Books</em></span></h1>
<p>{len(ORDER)} subjects, {total} cards. Pick a subject.</p></div>{sections}<p id="none" class="hidden">Nothing matches.</p></main>"""
    extra = (":root{--a:#1262d6}main{margin-left:0}h2{--a:var(--blue)}.subject{display:flex;flex-direction:column;color:var(--ink)}"
             ".subject h3{font-size:14px}.subject p{flex:1;margin:8px 2px;color:var(--soft);font-size:12.5px}"
             ".meter{height:5px;border-radius:5px;background:var(--tint);overflow:hidden}.meter i{display:block;height:100%;width:0;background:#1f9d50}"
             ".done-text{color:var(--soft);margin-top:4px}")
    (ROOT / "index.html").write_text(page("Pocket Guides", body, (SRC / "index.js").read_text(encoding="utf-8"), extra), encoding="utf-8")
    cheatsheets(titles, recall)
    CACHE.write_text(json.dumps(USED, indent=0), encoding="utf-8")
    print(f"built {len(ORDER)} books, {total} cards")


if __name__ == "__main__":
    build()
