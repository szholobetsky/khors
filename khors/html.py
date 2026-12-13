"""khors — the drawer's preview: the same blocks as the .odt / .odp, as HTML (everything escaped). Formulas and
diagrams are left for the page to draw (KaTeX, mermaid): `<span class="kh-math" data-tex=… data-display=…>` and
`<pre class="mermaid">`. Each top block carries data-line / data-end — its lines in the markdown (for the cursor
and the selection later).

`write_html` makes the same blocks a standalone .html file in a theme: tables as tables, each formula the page drew
as MathML (every browser draws MathML itself — no KaTeX needed to read the file), each diagram the page drew as its
SVG. What was not drawn (the console, a page without KaTeX / mermaid) stays as TeX / mermaid source, and only then
the file loads KaTeX and mermaid from the CDN to draw them when opened.
"""
import re
from html import escape, unescape

from .mdparse import HEAD_NUMBER, blocks, inline, math_key, outline, para_spans
from .themes import colours

KATEX = "https://cdn.jsdelivr.net/npm/katex@0.16.21/dist/"
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"


def spans(sp):
    out = []
    for s in sp:
        k = s[0]
        if k == "t":
            out.append(escape(s[1]))
        elif k == "b":
            out.append(f"<strong>{spans(s[1])}</strong>")
        elif k == "i":
            out.append(f"<em>{spans(s[1])}</em>")
        elif k == "s":
            out.append(f"<del>{spans(s[1])}</del>")
        elif k == "code":
            out.append(f"<code>{escape(s[1])}</code>")
        elif k == "math":
            out.append(f'<span class="kh-math" data-display="0" data-tex="{escape(s[1])}">{escape(s[1])}</span>')
        elif k == "link":
            url = s[2] if s[2].split(":", 1)[0].lower() in ("http", "https", "mailto") or ":" not in s[2] else "#"
            out.append(f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{spans(s[1])}</a>')
        elif k == "br":
            out.append("<br>")
    return "".join(out)


def block(b, numbered, counters):
    k = b["k"]
    if k == "h":
        text = b["text"]
        num = ""
        if numbered and b["level"] in counters["map"]:
            lv = counters["map"][b["level"]]
            c = counters["n"]
            c[lv - 1] += 1
            for j in range(lv, len(c)):
                c[j] = 0
            num = ".".join(str(x) for x in c[:lv]) + (". " if lv == 1 else " ")
            text = HEAD_NUMBER.sub("", text)
        lv = min(b["level"], 6)
        return f'<h{lv}>{escape(num)}{spans(inline(text))}</h{lv}>'
    if k == "p":
        return f"<p>{spans(para_spans(b['lines']))}</p>"
    if k == "quote":
        return "<blockquote>" + "".join(block(c, numbered, counters) for c in b["children"]) + "</blockquote>"
    if k == "list":
        tag = "ol" if b["ordered"] else "ul"
        start = f' start="{b["start"]}"' if b["ordered"] and b["start"] != 1 else ""
        items = "".join(("<li class=\"task\" style=\"list-style: none; margin-left: -1.1em\">" if "task" in it else "<li>") + f"{spans(inline(it['text']))}"
                        + "".join(block(c, numbered, counters) for c in it["children"]) + "</li>" for it in b["items"])
        return f"<{tag}{start}>{items}</{tag}>"
    if k == "table":
        head = "".join(f'<th style="text-align:{b["align"][c]}">{spans(inline(x))}</th>' for c, x in enumerate(b["head"]))
        rows = "".join("<tr>" + "".join(f'<td style="text-align:{b["align"][c]}">{spans(inline(x))}</td>'
                                        for c, x in enumerate(r)) + "</tr>" for r in b["rows"])
        return f'<table class="kh-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'
    if k == "code":
        return f"<pre><code>{escape(b['text'])}</code></pre>"
    if k == "math":
        return f'<div class="kh-math" data-display="1" data-tex="{escape(b["tex"])}">{escape(b["tex"])}</div>'
    if k == "mermaid":
        return f'<pre class="mermaid">{escape(b["src"])}</pre>'
    if k == "hr":
        return "<hr>"
    return ""


def render(md, numbered=False, wrap=True):
    bl = blocks(md)
    title_at, level_map = outline(bl)
    counters = {"map": level_map, "n": [0] * 6}
    out = []
    for i, b in enumerate(bl):
        inner = (f'<h1 class="kh-title">{spans(inline(b["text"]))}</h1>' if i == title_at
                 else block(b, numbered, counters))
        out.append(f'<div class="kh-block" data-line="{b["line"]}" data-end="{b["end"]}">{inner}</div>' if wrap
                   else inner)
    return ("" if wrap else "\n").join(out)


def _mathml(entry, display):
    """What the page sent for a formula ("<math …>" or {"mathml", …}) -> the <math> element, or None."""
    mml = entry.get("mathml") if isinstance(entry, dict) else entry
    m = re.search(r"<math[\s>].*?</math>", mml or "", re.S)
    if not m:
        return None
    mml = m.group(0)
    if "xmlns=" not in mml.split(">", 1)[0]:
        mml = mml.replace("<math", '<math xmlns="http://www.w3.org/1998/Math/MathML"', 1)
    mml = re.sub(r'\sdisplay="[^"]*"', "", mml, count=1)
    return mml.replace("<math", '<math display="block"', 1) if display else mml


def _clean_svg(svg):
    """A diagram's SVG as the page drew it, without what could run in the file: scripts, HTML inside, on* handlers,
    javascript: links."""
    m = re.search(r"<svg[\s>].*</svg>", svg or "", re.S)
    if not m:
        return None
    svg = m.group(0)
    svg = re.sub(r"<(script|foreignObject)\b.*?</\1\s*>", "", svg, flags=re.S | re.I)
    svg = re.sub(r"<(script|foreignObject)\b[^>]*/>", "", svg, flags=re.I)
    svg = re.sub(r"""\son\w+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", "", svg, flags=re.I)
    return re.sub(r"""(href\s*=\s*["'])\s*javascript:[^"']*""", r"\1#", svg, flags=re.I)


def _css(theme):
    c = colours(theme)
    serif = "serif" in c["FONT"].lower()
    font = f"'{c['FONT']}', " + ("'Times New Roman', Georgia, serif" if serif else "'Segoe UI', Arial, sans-serif")
    return f"""body {{ margin: 0; background: {c['BG']}; color: {c['TEXT']}; font-family: {font}; line-height: 1.55; }}
main {{ max-width: 52rem; margin: 0 auto; padding: 2.5rem 1.5rem 4rem; }}
h1, h2, h3, h4, h5, h6 {{ color: {c['ACCENT']}; line-height: 1.25; margin: 1.6em 0 .5em; }}
h1.kh-title {{ font-size: 2.1em; margin-top: .2em; padding-bottom: .3em; border-bottom: 2px solid {c['ACCENT']}; }}
a {{ color: {c['ACCENT']}; }}
code {{ background: {c['SURFACE']}; border: 1px solid {c['BORDER']}33; border-radius: 3px; padding: 0 .25em; font-size: .92em; }}
pre {{ background: {c['SURFACE']}; border: 1px solid {c['BORDER']}55; border-radius: 4px; padding: .8em 1em; overflow: auto; }}
pre code {{ background: none; border: 0; padding: 0; }}
blockquote {{ margin: 1em 0; padding: .2em 1em; border-left: 4px solid {c['ACCENT']}; color: {c['MUTED']}; background: {c['SURFACE']}; }}
table.kh-table {{ border-collapse: collapse; margin: 1em 0; max-width: 100%; overflow-x: auto; display: block; }}
table.kh-table th, table.kh-table td {{ border: 1px solid {c['BORDER']}; padding: .35em .7em; }}
table.kh-table th {{ background: {c['ACCENT']}; color: {c['ON']}; }}
table.kh-table tbody tr:nth-child(even) {{ background: {c['SURFACE']}; }}
hr {{ border: 0; border-top: 1px solid {c['BORDER']}; margin: 2em 0; }}
math[display="block"], div.kh-math {{ margin: .8em 0; overflow-x: auto; overflow-y: hidden; }}
div.kh-diagram, pre.mermaid {{ margin: 1em 0; text-align: center; background: none; border: 0; }}
div.kh-diagram svg {{ max-width: 100%; height: auto; }}
@media print {{ main {{ max-width: none; padding: 0; }} pre, table, div.kh-diagram {{ break-inside: avoid; }} }}
"""


def document(md, theme="strict", numbered=False, math=None, diagrams=None, title=None, lang="en"):
    """The whole .html as a string (see the module's note)."""
    math, diagrams = math or {}, list(diagrams or [])
    body = render(md, numbered, wrap=False)
    left = {"math": False, "mermaid": False}

    def put_math(m):
        display = m.group(1) == "1"
        tex = unescape(m.group(2))
        e = math.get(math_key(tex, display)) or math.get(math_key(tex, not display))
        mml = _mathml(e, display) if e else None
        if mml:
            return mml
        left["math"] = True
        return m.group(0)
    body = re.sub(r'<(?:span|div) class="kh-math" data-display="([01])" data-tex="([^"]*)">.*?</(?:span|div)>',
                  put_math, body, flags=re.S)
    n = iter(range(len(re.findall(r'<pre class="mermaid">', body))))

    def put_svg(m):
        i = next(n)
        svg = _clean_svg(diagrams[i]) if i < len(diagrams) and isinstance(diagrams[i], str) else None
        if svg:
            return f'<div class="kh-diagram">{svg}</div>'
        left["mermaid"] = True
        return m.group(0)
    body = re.sub(r'<pre class="mermaid">.*?</pre>', put_svg, body, flags=re.S)

    if not title:
        bl = blocks(md)
        at = outline(bl)[0]
        heads = [b for b in bl if b["k"] == "h"]
        b = bl[at] if at is not None and at < len(bl) else (heads[0] if heads else None)
        title = re.sub(r"[*_`$\[\]]", "", b["text"]).strip() if b else "document"
    head = [f'<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">',
            '<meta name="generator" content="khors">', f"<title>{escape(title)}</title>", f"<style>{_css(theme)}</style>"]
    tail = []
    if left["math"]:
        head.append(f'<link rel="stylesheet" href="{KATEX}katex.min.css">')
        tail.append(f'<script src="{KATEX}katex.min.js"></script>')
        tail.append("<script>if (window.katex) document.querySelectorAll('.kh-math').forEach(function (el) {"
                    " try { katex.render(el.dataset.tex, el, {displayMode: el.dataset.display === '1',"
                    " throwOnError: false}); } catch (e) {} });</script>")
    if left["mermaid"]:
        dark = colours(theme)["BG"]
        dark = sum(int(dark[i:i + 2], 16) for i in (1, 3, 5)) < 384
        tail.append(f'<script src="{MERMAID}"></script>')
        tail.append("<script>if (window.mermaid) { mermaid.initialize({startOnLoad: false, theme: '"
                    + ("dark" if dark else "default") + "'}); mermaid.run({querySelector: 'pre.mermaid'}); }</script>")
    return (f'<!DOCTYPE html>\n<html lang="{escape(lang)}">\n<head>\n' + "\n".join(head) + "\n</head>\n<body>\n<main>\n"
            + body + "\n</main>\n" + "\n".join(tail) + ("\n" if tail else "") + "</body>\n</html>\n")


def write_html(md, path=None, theme="strict", numbered=False, math=None, diagrams=None, title=None):
    """As write_odt: the bytes of the file; written to `path` when given."""
    blob = document(md, theme, numbered, math, diagrams, title).encode("utf-8")
    if path:
        with open(path, "wb") as f:
            f.write(blob)
    return blob
