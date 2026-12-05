"""khors — markdown -> .odp (ODF slides, 16:9), standard library only; the same blocks as odt.py.

The deck: the first heading, when its level is used only once, is the title slide (+ the paragraph under it as
the subtitle); every heading of the next level starts a slide (no title heading: every heading of the top level
does); deeper headings inside a slide are bold lines. A slide's body: list items (nested by indent; numbers of an
ordered list put by Python — Impress ignores Writer's list numbering), paragraphs, quotes, code; then its figures
— tables, display formulas (MathML from the page), diagrams (SVG / PNG from the page) — below the text, scaled to
the room left. An inline formula stays as its TeX text (Impress has no formula inside a line of text).

measure(md) -> what Python can count without a model: slides, items, words, and the lines a slide's text would
take (~60 characters a line at 20 pt, 9 lines fit) -> overflowing slides (simrgl DOCUMENT_EDITOR.md, R1).
"""
import re
from xml.sax.saxutils import escape

from .mdparse import HEAD_NUMBER, blocks, inline, math_key, para_spans, plain
from .odt import FONTS, NS as _NS, Writer, _text, pack
from .themes import colours, paint

NS = _NS + ' xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0"'
W, H = 28.0, 15.75          # cm, 16:9
BODY_X, BODY_Y, BODY_W = 1.5, 3.6, 25.0
BODY_H = H - BODY_Y - 0.9
CHARS_PER_LINE, LINES_FIT = 60, 9
LINE_CM = 0.95              # a 20 pt line with its spacing

STYLES = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles {NS}>{FONTS}<office:styles>
<style:default-style style:family="graphic"><style:text-properties fo:font-family="&apos;{{FONT}}&apos;"
 fo:color="{{TEXT}}" fo:language="uk" fo:country="UA"/></style:default-style>
</office:styles><office:automatic-styles>
<style:page-layout style:name="PM1"><style:page-layout-properties fo:page-width="{W}cm" fo:page-height="{H}cm"
 fo:margin-top="0cm" fo:margin-bottom="0cm" fo:margin-left="0cm" fo:margin-right="0cm"/></style:page-layout>
<style:style style:name="Mdp1" style:family="drawing-page"><style:drawing-page-properties draw:fill="solid"
 draw:fill-color="{{BG}}"/></style:style>
</office:automatic-styles><office:master-styles>
<style:master-page style:name="Khors" style:page-layout-name="PM1" draw:style-name="Mdp1"/>
</office:master-styles></office:document-styles>"""

AUTO = """
<style:style style:name="dpT" style:family="drawing-page"><style:drawing-page-properties draw:fill="solid"
 draw:fill-color="{{ACCENT}}"/></style:style>
<style:style style:name="bar" style:family="graphic"><style:graphic-properties draw:stroke="none"
 draw:fill="solid" draw:fill-color="{{ACCENT}}"/></style:style>
<style:style style:name="D" style:family="text"><style:text-properties fo:color="{{ACCENT}}" fo:font-weight="bold"/>
</style:style>
<style:style style:name="fr" style:family="graphic"><style:graphic-properties draw:stroke="none" draw:fill="none"
 draw:textarea-vertical-align="top" draw:auto-grow-height="false" fo:padding="0cm"/></style:style>
<style:style style:name="frc" style:family="graphic"><style:graphic-properties draw:stroke="none" draw:fill="none"
 draw:textarea-vertical-align="middle" fo:padding="0cm"/></style:style>
<style:style style:name="pic" style:family="graphic"><style:graphic-properties draw:stroke="none" draw:fill="none"/>
</style:style>
<style:style style:name="ln" style:family="graphic"><style:graphic-properties draw:stroke="solid"
 svg:stroke-color="{{ACCENT}}" svg:stroke-width="0.04cm"/></style:style>
<style:style style:name="Ptitle" style:family="paragraph"><style:text-properties fo:font-size="30pt"
 fo:font-weight="bold" fo:color="{{ACCENT}}"/></style:style>
<style:style style:name="Pbig" style:family="paragraph"><style:paragraph-properties fo:text-align="center"/>
 <style:text-properties fo:font-size="40pt" fo:font-weight="bold" fo:color="{{ON}}"/></style:style>
<style:style style:name="Psub" style:family="paragraph"><style:paragraph-properties fo:text-align="center"
 fo:margin-top="0.4cm"/><style:text-properties fo:font-size="22pt" fo:color="{{ON}}"/></style:style>
<style:style style:name="Pbody" style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.25cm"/>
 <style:text-properties fo:font-size="20pt" fo:color="{{TEXT}}"/></style:style>
<style:style style:name="Psubh" style:family="paragraph"><style:paragraph-properties fo:margin-top="0.15cm"
 fo:margin-bottom="0.2cm"/><style:text-properties fo:font-size="20pt" fo:font-weight="bold" fo:color="{{ACCENT}}"/>
</style:style>
<style:style style:name="Pquote" style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.25cm"
 fo:margin-left="0.8cm"/><style:text-properties fo:font-size="18pt" fo:font-style="italic" fo:color="{{MUTED}}"/>
</style:style>
<style:style style:name="Pcode" style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.2cm"/>
 <style:text-properties style:font-name="Liberation Mono" fo:font-size="14pt" fo:color="{{TEXT}}"/></style:style>
<style:style style:name="Pcell" style:family="paragraph"><style:text-properties fo:font-size="14pt"
 fo:color="{{TEXT}}"/></style:style>
<style:style style:name="Phead" style:family="paragraph"><style:text-properties fo:font-size="14pt"
 fo:font-weight="bold" fo:color="{{ACCENT}}"/></style:style>
<style:style style:name="Pfig" style:family="paragraph"><style:paragraph-properties fo:text-align="center"/>
 <style:text-properties fo:font-size="20pt"/></style:style>
<style:style style:name="cellH" style:family="table-cell"><style:graphic-properties draw:fill="solid"
 draw:fill-color="{{SURFACE}}"/><style:paragraph-properties fo:border="0.03cm solid {{BORDER}}"/>
 <style:table-cell-properties fo:border="0.03cm solid {{BORDER}}" fo:padding="0.12cm"/></style:style>
<style:style style:name="cellD" style:family="table-cell"><style:graphic-properties draw:fill="none"/>
 <style:table-cell-properties fo:border="0.03cm solid {{BORDER}}" fo:padding="0.12cm"/></style:style>
<style:style style:name="T26" style:family="text"><style:text-properties fo:font-size="26pt"/></style:style>
<style:style style:name="T22" style:family="text"><style:text-properties fo:font-size="22pt"/></style:style>
<style:style style:name="T18" style:family="text"><style:text-properties fo:font-size="18pt"/></style:style>"""

ITEM_STYLES = "".join(
    f'<style:style style:name="Pitem{d}" style:family="paragraph"><style:paragraph-properties '
    f'fo:margin-bottom="0.22cm" fo:margin-left="{0.9 + 0.9 * d:.1f}cm" fo:text-indent="-0.9cm"><style:tab-stops>'
    f'<style:tab-stop style:position="0cm"/></style:tab-stops></style:paragraph-properties><style:text-properties '
    f'fo:font-size="{20 - 2 * min(d, 2)}pt" fo:color="{{{{TEXT}}}}"/></style:style>' for d in range(5))


def deck(md):
    """-> {"title", "subtitle"}, [{"title", "blocks"}]"""
    bl = blocks(md)
    levels = sorted({b["level"] for b in bl if b["k"] == "h"})
    title = {"title": "", "subtitle": ""}
    i = 0
    if bl and bl[0]["k"] == "h" and levels and bl[0]["level"] == levels[0] \
            and sum(1 for b in bl if b["k"] == "h" and b["level"] == levels[0]) == 1:
        title["title"] = bl[0]["text"]
        i = 1
        if i < len(bl) and bl[i]["k"] == "p":
            title["subtitle"] = " ".join(x.strip() for x in bl[i]["lines"])
            i += 1
        levels = levels[1:]
    slide_level = levels[0] if levels else None
    slides = []
    for b in bl[i:]:
        if b["k"] == "h" and b["level"] == slide_level:
            slides.append({"title": b["text"], "blocks": []})
        else:
            if not slides:
                slides.append({"title": "", "blocks": []})
            slides[-1]["blocks"].append(b)
    return title, slides


def title_xml(spans_xml, n):
    """The title on one line: 30 pt fits ~43 characters across the 25 cm box; longer -> 26 / 22 / 18 pt."""
    size = next((s for s, fitn in ((None, 43), ("T26", 50), ("T22", 59), ("T18", 72)) if n <= fitn), "T18")
    return spans_xml if size is None else f'<text:span text:style-name="{size}">{spans_xml}</text:span>'


def frame(x, y, w, h, inner, style="fr"):
    return (f'<draw:frame draw:style-name="{style}" svg:x="{x:.2f}cm" svg:y="{y:.2f}cm" svg:width="{w:.2f}cm" '
            f'svg:height="{h:.2f}cm"><draw:text-box>{inner}</draw:text-box></draw:frame>')


class Slides(Writer):
    """Odt's Writer for spans, formulas and pictures; its own blocks."""

    def spans(self, sp):
        # no formula objects inside a line of text in Impress: the TeX as italic text
        sp = [("i", [("t", s[1])]) if s[0] == "math" else s for s in sp]
        out = []
        for s in sp:       # Impress drops a link whose text sits in a span: the link's text plain
            if s[0] == "link":
                out.append(f'<text:a xlink:type="simple" xlink:href="{escape(s[2], {chr(34): "&quot;"})}">'
                           f'{escape(plain(s[1]))}</text:a>')
            else:
                out.append(super().spans([s]))
        return "".join(out)

    def lines(self, bl, depth=0, out=None, figs=None):
        """Text paragraphs and their estimated line count; figures apart."""
        out = [] if out is None else out
        figs = [] if figs is None else figs
        for b in bl:
            k = b["k"]
            if k == "p":
                sp = para_spans(b["lines"])
                out.append((f'<text:p text:style-name="Pbody">{self.spans(sp)}</text:p>', len(plain(sp))))
            elif k == "h":
                text = HEAD_NUMBER.sub("", b["text"]) if self.numbered else b["text"]
                out.append((f'<text:p text:style-name="Psubh">{self.spans(inline(text))}</text:p>', len(text)))
            elif k == "quote":
                for c in b["children"]:
                    if c["k"] == "p":
                        sp = para_spans(c["lines"])
                        out.append((f'<text:p text:style-name="Pquote">{self.spans(sp)}</text:p>', len(plain(sp))))
                    else:
                        self.lines([c], depth, out, figs)
            elif k == "list":
                for n, it in enumerate(b["items"]):
                    mark = f'{b["start"] + n}.' if b["ordered"] else "–"
                    sp = inline(it["text"])
                    d = min(depth, 4)
                    out.append((f'<text:p text:style-name="Pitem{d}"><text:span text:style-name="D">{mark}</text:span>'
                                f'<text:tab/>{self.spans(sp)}</text:p>', len(plain(sp)) + 4 * d))
                    self.lines(it["children"], depth + 1, out, figs)
            elif k == "code":
                for line in b["text"].split("\n"):
                    out.append((f'<text:p text:style-name="Pcode">{_text(line) or " "}</text:p>', 1))
            elif k in ("table", "math", "mermaid"):
                figs.append(b)
            # hr: nothing on a slide
        return out, figs

    def table_frame(self, b, x, y, w, h):
        ncol = len(b["head"])
        lens = [max([len(plain(inline(b["head"][c])))] + [len(plain(inline(r[c]))) for r in b["rows"]]) ** 0.5
                for c in range(ncol)]
        tot = sum(max(l, 2.0) for l in lens) or 1
        self.n_tab += 1
        name = f"Table{self.n_tab}"
        for c, l in enumerate(lens):
            self.auto.append(f'<style:style style:name="{name}.C{c}" style:family="table-column">'
                             f'<style:table-column-properties style:column-width="{w * max(l, 2.0) / tot:.2f}cm"/>'
                             f'</style:style>')
        cols = "".join(f'<table:table-column table:style-name="{name}.C{c}"/>' for c in range(ncol))

        def row(cells, head):
            return "<table:table-row>" + "".join(
                f'<table:table-cell table:style-name="{"cellH" if head else "cellD"}" office:value-type="string">'
                f'<text:p text:style-name="{"Phead" if head else "Pcell"}">{self.spans(inline(cells[c]))}</text:p>'
                f'</table:table-cell>' for c in range(ncol)) + "</table:table-row>"
        rows = row(b["head"], True) + "".join(row(r, False) for r in b["rows"])
        return (f'<draw:frame draw:style-name="pic" svg:x="{x:.2f}cm" svg:y="{y:.2f}cm" svg:width="{w:.2f}cm" '
                f'svg:height="{h:.2f}cm"><table:table table:name="{name}">{cols}{rows}</table:table></draw:frame>')

    def figure(self, b, x, y, w, h):
        if b["k"] == "table":
            rows = 1 + len(b["rows"])
            return self.table_frame(b, x, y, w, min(h, rows * 0.9)), min(h, rows * 0.9)
        if b["k"] == "math":
            f = self.formula(b["tex"], True)
            if not f:
                inner = f'<text:span text:style-name="D">{escape(b["tex"])}</text:span>'
                return frame(x, y, w, min(h, 2.4), f'<text:p text:style-name="Pfig">{inner}</text:p>'), min(h, 2.4)
            # in Impress a formula is its own frame on the slide, not inside a text box, and it needs a size:
            # the one the page measured (KaTeX at 16 px -> a slide's 20 pt: x 1.7), else a guess
            e = self.math_entry(b["tex"], True)
            try:
                fw, fh = float(e["w"]) * 2.54 / 96 * 1.7, float(e["h"]) * 2.54 / 96 * 1.7
            except (KeyError, TypeError, ValueError):
                n = len(re.sub(r"\\[a-zA-Z]+|[{}^_ ]", "x", b["tex"]))
                fw, fh = n * 0.45, (2.2 if re.search(r"\\(frac|sum|int|prod)", b["tex"]) else 1.4)
            k = min(1.0, w / fw if fw else 1.0, h / fh if fh else 1.0)
            fw, fh = fw * k, fh * k
            f = f.replace('text:anchor-type="as-char" ', "").replace(
                'draw:style-name="fd"', f'draw:style-name="pic" svg:x="{x + (w - fw) / 2:.2f}cm" svg:y="{y:.2f}cm" '
                f'svg:width="{fw:.2f}cm" svg:height="{fh:.2f}cm"')
            return f, fh
        data = self.diagrams[self.n_mermaid] if self.n_mermaid < len(self.diagrams) else None
        self.n_mermaid += 1
        pic = self.picture(data, w, h, grow=2.5)          # a slide is read from afar: a small diagram grows
        if not pic:
            src = "".join(f'<text:p text:style-name="Pcode">{_text(l) or " "}</text:p>' for l in b["src"].split("\n"))
            return frame(x, y, w, h, src), h
        m = re.search(r'svg:width="([\d.]+)cm" svg:height="([\d.]+)cm"', pic)
        fw, fh = float(m.group(1)), float(m.group(2))
        pic = pic.replace('text:anchor-type="as-char" ', "").replace(
            'draw:style-name="fi"', f'draw:style-name="pic" svg:x="{x + (w - fw) / 2:.2f}cm" svg:y="{y:.2f}cm"')
        return pic, fh

    def slide(self, s):
        paras, figs = self.lines(s["blocks"])
        text_lines = sum(max(1, -(-n // CHARS_PER_LINE)) for _, n in paras)
        text_h = min(BODY_H, text_lines * LINE_CM) if paras else 0.0
        body = []
        if paras:
            body.append(frame(BODY_X, BODY_Y, BODY_W, text_h if figs else BODY_H, "".join(p for p, _ in paras)))
        y = BODY_Y + text_h + (0.3 if paras else 0)
        room = BODY_Y + BODY_H - y
        if figs:
            share = max(1.5, room / len(figs))
            for b in figs:
                xml, used = self.figure(b, BODY_X, y, BODY_W, share)
                body.append(xml)
                y += used + 0.3
        t = HEAD_NUMBER.sub("", s["title"]) if self.numbered else s["title"]
        tspans = inline(t)
        head = ""
        if t:
            head = ('<draw:rect draw:style-name="bar" svg:x="0cm" svg:y="1.0cm" svg:width="0.6cm" svg:height="1.6cm"/>'
                    + frame(1.5, 0.9, W - 3, 2.0, f'<text:p text:style-name="Ptitle">'
                            f'{title_xml(self.spans(tspans), len(plain(tspans)))}</text:p>')
                    + f'<draw:line draw:style-name="ln" svg:x1="1.5cm" svg:y1="3.0cm" svg:x2="{W - 1.5}cm" svg:y2="3.0cm"/>')
        return head + "".join(body)


def write_odp(md, path=None, theme="strict", numbered=False, math=None, diagrams=None):
    """markdown -> .odp bytes (and the file, when a path is given)."""
    w = Slides(math, diagrams, numbered, colours(theme)["TEXT"])
    title, sl = deck(md)
    pages = []
    if title["title"]:
        inner = f'<text:p text:style-name="Pbig">{w.spans(inline(title["title"]))}</text:p>'
        if title["subtitle"]:
            inner += f'<text:p text:style-name="Psub">{w.spans(inline(title["subtitle"]))}</text:p>'
        pages.append(frame(2, 3, W - 4, H - 6, inner, "frc"))
    for s in sl:
        pages.append(w.slide(s))
    xml = "".join(f'<draw:page draw:name="s{i + 1}" draw:master-page-name="Khors"'
                  + (' draw:style-name="dpT"' if i == 0 and title["title"] else "") + f'>{p}</draw:page>'
                  for i, p in enumerate(pages))
    content = (f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-content {NS}>{FONTS}'
               f'<office:automatic-styles>{AUTO}{ITEM_STYLES}{"".join(w.auto)}</office:automatic-styles>'
               f'<office:body><office:presentation>{xml}</office:presentation></office:body></office:document-content>')
    return pack("application/vnd.oasis.opendocument.presentation", paint(STYLES, theme), paint(content, theme),
                w.files, path)


def measure(md):
    title, sl = deck(md)
    over, worst = [], 0
    w = Slides()
    for i, s in enumerate(sl, 1):
        paras, _ = w.lines(s["blocks"])
        lines = sum(max(1, -(-n // CHARS_PER_LINE)) for _, n in paras)
        worst = max(worst, lines)
        if lines > LINES_FIT:
            over.append(i)
    return {"title_slide": bool(title["title"]), "slides": len(sl), "overflow": over, "lines_max": worst}
