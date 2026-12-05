"""khors — the drawer's preview: the same blocks as the .odt / .odp, as HTML (everything escaped). Formulas and
diagrams are left for the page to draw (KaTeX, mermaid): `<span class="kh-math" data-tex=… data-display=…>` and
`<pre class="mermaid">`. Each top block carries data-line / data-end — its lines in the markdown (for the cursor
and the selection later).
"""
from html import escape

from .mdparse import HEAD_NUMBER, blocks, inline, outline, para_spans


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
        items = "".join(f"<li>{spans(inline(it['text']))}"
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


def render(md, numbered=False):
    bl = blocks(md)
    title_at, level_map = outline(bl)
    counters = {"map": level_map, "n": [0] * 6}
    out = []
    for i, b in enumerate(bl):
        inner = (f'<h1 class="kh-title">{spans(inline(b["text"]))}</h1>' if i == title_at
                 else block(b, numbered, counters))
        out.append(f'<div class="kh-block" data-line="{b["line"]}" data-end="{b["end"]}">{inner}</div>')
    return "".join(out)
