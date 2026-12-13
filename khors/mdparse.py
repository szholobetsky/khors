"""khors — the one markdown parser: the drawer's preview (html.py), .odt (odt.py) and .odp (odp.py) all read the
same blocks, so what the person sees is what the file gets. Standard library only.

The markdown: `#`…`######` headings, paragraphs (a line ending with two spaces or `\\` breaks), `-` / `*` / `+`
lists and `1.` lists (nested by indent), `>` quotes, pipe tables, ``` fences (```mermaid = a diagram, ```math =
a display formula), `$$ … $$` / `\\[ … \\]` display formulas, `---` rules; inline `**bold**`, `*italic*`,
`~~struck~~`, `` `code` ``, `$tex$` / `\\( tex \\)`, `[text](url)`, `<url>`, `<br>`.

Numbers are not the text's business (concepts/DOCUMENT_EDITOR.md §3a): an ordered list is numbered by the export,
whatever numbers the lines carry; headings are numbered by the export when asked (`numbered`).

blocks(md) -> [{"k": kind, "line": first line (0-based), "end": line after the last, ...}]
  h        level, text
  p        lines (each a raw line; `hard` breaks kept by the renderers)
  list     ordered, start, items: [{"text", "children": [blocks], "task"?}]
           an item "[ ] …" / "[x] …" (a task list) gets task False / True and its text begins with ☐ / ☑
  quote    children: [blocks]
  table    head: [cell], align: [left|center|right], rows: [[cell]]
  code     lang, text
  math     tex (display)
  mermaid  src
  hr
inline(text) -> [span]; span = ("t", s) ("b", spans) ("i", spans) ("s", spans) ("code", s) ("math", tex)
  ("link", spans, url) ("br",)
"""
import re

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([\w+-]*)\s*$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
HR = re.compile(r"^\s{0,3}((\*\s*){3,}|(-\s*){3,}|(_\s*){3,})$")
ITEM = re.compile(r"^(\s*)([-*+•]|\d{1,9}[.)])\s+(.*)$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")
QUOTE = re.compile(r"^\s{0,3}>\s?(.*)$")
TASK = re.compile(r"^\\?\[([ xX])\\?\](?:\s+|$)")   # a task list item: - [ ] / - [x]; "\[ ]" too (an editor escaped it)
BOX = {False: "\u2610", True: "\u2611"}            # ☐ ☑ — shown the same in the preview, .odt and .odp


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    out, cur, i = [], "", 0
    while i < len(s):                       # split on | not escaped and not inside `code`
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cur += "|"; i += 2; continue
        if c == "`":
            j = s.find("`", i + 1)
            if j > i:
                cur += s[i:j + 1]; i = j + 1; continue
        if c == "|":
            out.append(cur.strip()); cur = ""
        else:
            cur += c
        i += 1
    out.append(cur.strip())
    return out


def _starts_block(lines, i):
    """Does line i open a block other than a paragraph (so a paragraph ends before it)?"""
    s = lines[i]
    if not s.strip():
        return True
    if FENCE.match(s) or HEADING.match(s) or HR.match(s) or QUOTE.match(s) or ITEM.match(s):
        return True
    t = s.strip()
    if t.startswith("$$") or t.startswith("\\["):
        return True
    if "|" in s and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
        return True
    return False


def blocks(md, base=0):
    lines = md.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return _blocks(lines, 0, len(lines), base)


def _blocks(lines, i, n, base):
    out = []
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        start = i
        m = FENCE.match(line)
        if m:
            mark, lang = m.group(2), m.group(3).lower()
            j = i + 1
            while j < n and not (lines[j].strip().startswith(mark[0] * len(mark))
                                 and lines[j].strip().strip(mark[0]) == ""):
                j += 1
            body = "\n".join(lines[i + 1:j])
            i = min(j + 1, n)
            if lang == "mermaid":
                out.append({"k": "mermaid", "src": body.strip()})
            elif lang == "math":
                out.append({"k": "math", "tex": body.strip()})
            else:
                out.append({"k": "code", "lang": lang, "text": body})
        elif line.strip().startswith("$$") or line.strip().startswith("\\["):
            opener = "$$" if line.strip().startswith("$$") else "\\["
            closer = "$$" if opener == "$$" else "\\]"
            rest = line.strip()[2:]
            if closer in rest:                                   # $$ x $$ on one line
                tex, after = rest.split(closer, 1)
                i += 1
            else:
                buf, j = [rest], i + 1
                while j < n and closer not in lines[j]:
                    buf.append(lines[j]); j += 1
                if j < n:
                    buf.append(lines[j].split(closer, 1)[0])
                tex = "\n".join(buf)
                i = min(j + 1, n)
            out.append({"k": "math", "tex": tex.strip()})
        elif HEADING.match(line):
            m = HEADING.match(line)
            out.append({"k": "h", "level": len(m.group(1)), "text": m.group(2)})
            i += 1
        elif HR.match(line):
            out.append({"k": "hr"})
            i += 1
        elif "|" in line and i + 1 < n and TABLE_SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
            head = _cells(line)
            align = []
            for c in _cells(lines[i + 1]):
                c = c.strip()
                align.append("center" if c.startswith(":") and c.endswith(":") else
                             "right" if c.endswith(":") else "left")
            rows, j = [], i + 2
            while j < n and lines[j].strip() and "|" in lines[j]:
                rows.append(_cells(lines[j])); j += 1
            width = max([len(head)] + [len(r) for r in rows])
            pad = lambda r: (r + [""] * width)[:width]
            out.append({"k": "table", "head": pad(head), "align": pad(align)[:width] if align else ["left"] * width,
                        "rows": [pad(r) for r in rows]})
            out[-1]["align"] = [a or "left" for a in out[-1]["align"]]
            i = j
        elif QUOTE.match(line):
            buf, j = [], i
            while j < n and lines[j].strip() and (QUOTE.match(lines[j]) or not _starts_block(lines, j)):
                q = QUOTE.match(lines[j])
                buf.append(q.group(1) if q else lines[j])
                j += 1
            out.append({"k": "quote", "children": _blocks(buf, 0, len(buf), base + i)})
            i = j
        elif ITEM.match(line):
            block, i = _list(lines, i, n, base)
            out.append(block)
        else:
            buf, j = [line], i + 1
            while j < n and lines[j].strip() and not _starts_block(lines, j):
                buf.append(lines[j]); j += 1
            out.append({"k": "p", "lines": buf})
            i = j
        out[-1]["line"], out[-1]["end"] = base + start, base + i
    return out


def _list(lines, i, n, base):
    """A list from line i: items at its marker's indent; deeper lines belong to the item (nested lists,
    continuation); a blank line followed by a deeper line stays in the item."""
    m = ITEM.match(lines[i])
    indent = len(m.group(1).expandtabs(4))
    ordered = m.group(2)[0].isdigit()
    start = int(m.group(2)[:-1]) if ordered else 1
    items = []
    while i < n:
        m = ITEM.match(lines[i])
        if not m or len(m.group(1).expandtabs(4)) != indent or m.group(2)[0].isdigit() != ordered:
            break
        text_lines, sub, j = [m.group(3)], [], i + 1
        content = indent + len(m.group(2)) + 1
        while j < n:
            s = lines[j]
            if not s.strip():
                k = j + 1
                if k < n and lines[k].strip() and len(lines[k]) - len(lines[k].lstrip()) > indent:
                    sub.append(""); j += 1; continue
                break
            ind = len(s.expandtabs(4)) - len(s.expandtabs(4).lstrip())
            mm = ITEM.match(s)
            if mm and ind <= indent:
                break
            if ind > indent:
                sub.append(s[min(content, ind):] if not sub and not mm else s)
            elif _starts_block(lines, j):
                break
            else:                                   # a lazy continuation of the item's text
                if sub:
                    sub.append(s)
                else:
                    text_lines.append(s.strip())
            j += 1
        children = []
        if sub:
            # the item's own deeper text lines before a nested list belong to its text
            k = 0
            while k < len(sub) and sub[k].strip() and not ITEM.match(sub[k]):
                text_lines.append(sub[k].strip()); k += 1
            rest = sub[k:]
            if rest:
                ind = min((len(r.expandtabs(4)) - len(r.expandtabs(4).lstrip()) for r in rest if r.strip()), default=0)
                rest = [r.expandtabs(4)[ind:] if r.strip() else "" for r in rest]
                children = _blocks(rest, 0, len(rest), base + i + 1 + k)
        text = " ".join(t for t in text_lines if t)
        item = {"text": text, "children": children}
        t = TASK.match(text)
        if t:
            item["task"] = t.group(1) != " "
            item["text"] = (BOX[item["task"]] + " " + text[t.end():]).rstrip()
        items.append(item)
        i = j
        while i < n and not lines[i].strip():          # blank lines between items of one list
            k = i + 1
            while k < n and not lines[k].strip():
                k += 1
            mm = ITEM.match(lines[k]) if k < n else None
            if mm and len(mm.group(1).expandtabs(4)) == indent and mm.group(2)[0].isdigit() == ordered:
                i = k
            else:
                break
    return {"k": "list", "ordered": ordered, "start": start, "items": items}, i


# ── inline ──────────────────────────────────────────────────────────────────

INLINE = re.compile(
    r"(?P<esc>\\[\\`*_{}\[\]()#+\-.!$|~<>])"
    r"|(?P<code>(?P<tick>`+)(?P<codetext>.+?)(?P=tick))"
    r"|\\\((?P<mathp>.+?)\\\)"
    r"|\$\$(?P<mathdd>[^$]+?)\$\$"
    r"|\$(?!\s)(?P<math>[^$\n]+?)(?<![\s\\])\$(?!\d)"
    r"|\*\*(?P<b1>.+?)\*\*(?!\*)|__(?P<b2>.+?)__(?!_)"
    r"|~~(?P<s>.+?)~~"
    r"|\*(?![\s*])(?P<i1>.+?)(?<![\s*])\*|(?<![\w])_(?![\s_])(?P<i2>.+?)(?<![\s_])_(?![\w])"
    r"|\[(?P<lt>[^\]]+)\]\((?P<lu>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|<(?P<auto>https?://[^>\s]+)>"
    r"|(?P<br><br\s*/?>)", re.I)


def inline(text):
    out, pos, buf = [], 0, []

    def flush():
        if "".join(buf):
            out.append(("t", "".join(buf)))
        buf.clear()
    for m in INLINE.finditer(text):
        if m.start() < pos:
            continue
        buf.append(text[pos:m.start()])
        g = m.groupdict()
        if g["esc"]:
            buf.append(g["esc"][1])
        else:
            flush()
            if g["code"]:
                out.append(("code", g["codetext"].strip() if g["codetext"].strip() else g["codetext"]))
            elif g["mathp"] is not None or g["mathdd"] is not None or g["math"] is not None:
                out.append(("math", (g["mathp"] or g["mathdd"] or g["math"]).strip()))
            elif g["b1"] or g["b2"]:
                out.append(("b", inline(g["b1"] or g["b2"])))
            elif g["s"]:
                out.append(("s", inline(g["s"])))
            elif g["i1"] or g["i2"]:
                out.append(("i", inline(g["i1"] or g["i2"])))
            elif g["lt"]:
                out.append(("link", inline(g["lt"]), g["lu"]))
            elif g["auto"]:
                out.append(("link", [("t", g["auto"])], g["auto"]))
            elif g["br"]:
                out.append(("br",))
        pos = m.end()
    buf.append(text[pos:])
    flush()
    return out


def para_spans(lines):
    """A paragraph's lines -> one span list; a line ending with two spaces or `\\` breaks the line."""
    spans = []
    for k, line in enumerate(lines):
        hard = line.endswith("  ") or line.rstrip().endswith("\\")
        s = line.strip()
        if s.endswith("\\") and not s.endswith("\\\\"):
            s = s[:-1].rstrip()
        spans.extend(inline(s))
        if k < len(lines) - 1:
            spans.append(("br",) if hard else ("t", " "))
    return spans


def plain(spans):
    """Spans -> plain text (for lengths, titles)."""
    out = []
    for sp in spans:
        if sp[0] in ("t", "code", "math"):
            out.append(sp[1])
        elif sp[0] in ("b", "i", "s", "link"):
            out.append(plain(sp[1]))
        elif sp[0] == "br":
            out.append(" ")
    return "".join(out)


HEAD_NUMBER = re.compile(r"^\s*(\d+(\.\d+)*)[.)]?\s+(?=\S)")


def walk(bl):
    """Every block, nested ones too, in document order."""
    for b in bl:
        yield b
        if b["k"] == "quote":
            yield from walk(b["children"])
        elif b["k"] == "list":
            for it in b["items"]:
                yield from walk(it["children"])


def _inline_math(spans):
    for sp in spans:
        if sp[0] == "math":
            yield sp[1]
        elif sp[0] in ("b", "i", "s", "link"):
            yield from _inline_math(sp[1])


def scan(md):
    """What the page must render before an export (KaTeX -> MathML, mermaid -> SVG), in document order:
    {"math": [{"tex", "display"}], "mermaid": [src]} — the same parser, so the keys match."""
    math, mermaid, seen = [], [], set()

    def add(tex, display):
        key = (tex, display)
        if key not in seen:
            seen.add(key); math.append({"tex": tex, "display": display})

    def texts(b):
        if b["k"] == "h":
            yield b["text"]
        elif b["k"] == "p":
            yield " ".join(b["lines"])
        elif b["k"] == "list":
            for it in b["items"]:
                yield it["text"]
        elif b["k"] == "table":
            yield from b["head"]
            for r in b["rows"]:
                yield from r
    for b in walk(blocks(md)):
        if b["k"] == "math":
            add(b["tex"], True)
        elif b["k"] == "mermaid":
            mermaid.append(b["src"])
        for t in texts(b):
            for tex in _inline_math(inline(t)):
                add(tex, False)
    return {"math": math, "mermaid": mermaid}


def math_key(tex, display):
    return ("D|" if display else "I|") + tex


def outline(bl):
    """The title and the heading levels: a first heading whose level is used only once is the title (not
    numbered); the levels under it are renumbered from 1. -> (index of the title or None, {md level: level})."""
    levels = sorted({b["level"] for b in bl if b["k"] == "h"})
    title_at = None
    if bl and bl[0]["k"] == "h" and levels and bl[0]["level"] == levels[0] \
            and sum(1 for b in bl if b["k"] == "h" and b["level"] == levels[0]) == 1:
        title_at = 0
        levels = levels[1:]
    return title_at, {lv: k + 1 for k, lv in enumerate(levels)}
