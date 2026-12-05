"""khors — markdown -> .odt (ODF text), standard library only (zipfile + strings).

From the blocks of mdparse.py. A theme paints the colours (themes.py). Formulas: MathML the page rendered with
KaTeX (`math`: {math_key(tex, display): "<math …>"}) goes in as an embedded formula object — ODF's own math, so
LibreOffice can edit it; without it the TeX stays as text. Diagrams: an SVG (or a PNG data URL) per ```mermaid
block, in order (`diagrams`), as an image; without it the source stays as code.

Numbers are the export's (concepts/DOCUMENT_EDITOR.md §3a): ordered lists are numbered by Writer; with
`numbered` the headings are numbered by Writer's outline numbering too (a number typed in a heading is dropped).
A first heading whose level is used only once is the title (not numbered); the levels under it start at 1.
"""
import base64
import re
import zipfile
from xml.sax.saxutils import escape, quoteattr

from .mdparse import HEAD_NUMBER, blocks, inline, math_key, outline, para_spans, plain
from .themes import colours, paint

NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
      'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
      'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
      'xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
      'xmlns:math="http://www.w3.org/1998/Math/MathML" office:version="1.3"')
FONTS = ('<office:font-face-decls>'
         '<style:font-face style:name="Liberation Sans" svg:font-family="&apos;Liberation Sans&apos;" '
         'style:font-family-generic="swiss"/>'
         '<style:font-face style:name="Liberation Serif" svg:font-family="&apos;Liberation Serif&apos;" '
         'style:font-family-generic="roman"/>'
         '<style:font-face style:name="Liberation Mono" svg:font-family="&apos;Liberation Mono&apos;" '
         'style:font-family-generic="modern" style:font-pitch="fixed"/></office:font-face-decls>')

PAGE_W, MARGIN = 21.0, 2.0
TEXT_W = PAGE_W - 2 * MARGIN            # 17 cm
HEAD_SIZE = {1: "17pt", 2: "14.5pt", 3: "12.5pt", 4: "11.5pt", 5: "11pt", 6: "11pt"}


def _heading_styles():
    out = []
    for k in range(1, 7):
        out.append(f'<style:style style:name="Heading_20_{k}" style:display-name="Heading {k}" '
                   f'style:family="paragraph" style:default-outline-level="{k}" style:next-style-name="Body">'
                   f'<style:paragraph-properties fo:margin-top="{0.55 if k <= 2 else 0.4}cm" fo:margin-bottom="0.2cm" '
                   f'fo:keep-with-next="always"/><style:text-properties fo:font-size="{HEAD_SIZE[k]}" '
                   f'fo:font-weight="bold" fo:color="{{{{ACCENT}}}}"/></style:style>')
    return "".join(out)


def _outline(numbered):
    out = ['<text:outline-style style:name="Outline">']
    for k in range(1, 11):
        fmt = ('style:num-format="1" style:num-suffix=". " ' if k == 1 else 'style:num-format="1" style:num-suffix=" " ') \
            if numbered and k <= 6 else 'style:num-format="" '
        out.append(f'<text:outline-level-style text:level="{k}" {fmt}text:display-levels="{k if numbered else 1}">'
                   '<style:list-level-properties text:list-level-position-and-space-mode="label-alignment">'
                   '<style:list-level-label-alignment text:label-followed-by="space"/>'
                   '</style:list-level-properties></text:outline-level-style>')
    out.append("</text:outline-style>")
    return "".join(out)


def styles_xml(numbered):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles {NS}>{FONTS}<office:styles>
<style:default-style style:family="paragraph"><style:paragraph-properties fo:line-height="115%"/>
 <style:text-properties fo:font-family="&apos;{{{{FONT}}}}&apos;" fo:font-size="11pt" fo:color="{{{{TEXT}}}}" fo:language="uk"
 fo:country="UA"/></style:default-style>
<style:style style:name="Standard" style:family="paragraph"/>
<style:style style:name="Body" style:display-name="Body Text" style:family="paragraph" style:parent-style-name="Standard">
 <style:paragraph-properties fo:margin-top="0cm" fo:margin-bottom="0.22cm"/></style:style>
<style:style style:name="Title" style:family="paragraph" style:next-style-name="Body"><style:paragraph-properties
 fo:margin-bottom="0.45cm" fo:padding-bottom="0.15cm" fo:border-bottom="1pt solid {{{{ACCENT}}}}"/>
 <style:text-properties fo:font-size="22pt" fo:font-weight="bold" fo:color="{{{{ACCENT}}}}"/></style:style>
{_heading_styles()}
<style:style style:name="ListText" style:family="paragraph" style:parent-style-name="Standard">
 <style:paragraph-properties fo:margin-top="0cm" fo:margin-bottom="0.08cm"/></style:style>
<style:style style:name="Quote" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties
 fo:margin-left="0.6cm" fo:margin-top="0cm" fo:margin-bottom="0.15cm" fo:padding-left="0.35cm"
 fo:border-left="2pt solid {{{{ACCENT}}}}" fo:border-right="none" fo:border-top="none" fo:border-bottom="none"/>
 <style:text-properties fo:color="{{{{MUTED}}}}"/></style:style>
<style:style style:name="Code" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties
 fo:margin-top="0.1cm" fo:margin-bottom="0.25cm" fo:padding="0.2cm" fo:background-color="{{{{SURFACE}}}}"
 fo:line-height="100%"/><style:text-properties style:font-name="Liberation Mono" fo:font-size="9pt"/></style:style>
<style:style style:name="Figure" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties
 fo:text-align="center" fo:margin-top="0.15cm" fo:margin-bottom="0.3cm"/></style:style>
<style:style style:name="Rule" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties
 fo:margin-top="0.2cm" fo:margin-bottom="0.35cm" fo:border-bottom="0.5pt solid {{{{BORDER}}}}"/>
 <style:text-properties fo:font-size="4pt"/></style:style>
<style:style style:name="TableText" style:family="paragraph" style:parent-style-name="Standard">
 <style:paragraph-properties fo:line-height="110%"/><style:text-properties fo:font-size="10pt"/></style:style>
<style:style style:name="TableHead" style:family="paragraph" style:parent-style-name="TableText">
 <style:text-properties fo:font-weight="bold" fo:color="{{{{ACCENT}}}}"/></style:style>
{_outline(numbered)}
</office:styles><office:automatic-styles><style:page-layout style:name="pm1"><style:page-layout-properties
 fo:page-width="{PAGE_W}cm" fo:page-height="29.7cm" fo:margin-top="{MARGIN}cm" fo:margin-bottom="{MARGIN}cm"
 fo:margin-left="{MARGIN}cm" fo:margin-right="{MARGIN}cm" fo:background-color="{{{{BG}}}}"/></style:page-layout>
</office:automatic-styles>
<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="pm1"/></office:master-styles>
</office:document-styles>"""


BULLETS = ["–", "•", "◦", "–", "•", "◦"]
NUM_FORMATS = [("1", "."), ("a", ")"), ("i", "."), ("1", "."), ("a", ")"), ("i", ".")]

TEXT_STYLES = """<style:style style:name="B" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>
<style:style style:name="I" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>
<style:style style:name="S" style:family="text"><style:text-properties style:text-line-through-style="solid"/></style:style>
<style:style style:name="C" style:family="text"><style:text-properties style:font-name="Liberation Mono" fo:font-size="9.5pt"
 fo:background-color="{{SURFACE}}"/></style:style>
<style:style style:name="Lk" style:family="text"><style:text-properties fo:color="{{ACCENT}}"
 style:text-underline-style="solid" style:text-underline-width="auto" style:text-underline-color="font-color"/></style:style>
<style:style style:name="fm" style:family="graphic"><style:graphic-properties style:vertical-pos="middle"
 style:vertical-rel="text" draw:ole-draw-aspect="1" fo:margin-left="0.05cm" fo:margin-right="0.05cm"/></style:style>
<style:style style:name="fd" style:family="graphic"><style:graphic-properties style:vertical-pos="top"
 style:vertical-rel="baseline" draw:ole-draw-aspect="1"/></style:style>
<style:style style:name="fi" style:family="graphic"><style:graphic-properties style:vertical-pos="top"
 style:vertical-rel="baseline" draw:stroke="none" draw:fill="none"/></style:style>"""


def svg_size_cm(svg):
    """An SVG's size in cm (96 px an inch), from its viewBox, else width / height in px."""
    head = svg[:3000]
    m = re.search(r'viewBox\s*=\s*["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', head)
    if m:
        w, h = float(m.group(1)), float(m.group(2))
    else:
        mw = re.search(r'\swidth\s*=\s*["\']([\d.]+)(px)?["\']', head)
        mh = re.search(r'\sheight\s*=\s*["\']([\d.]+)(px)?["\']', head)
        w, h = (float(mw.group(1)) if mw else 600.0), (float(mh.group(1)) if mh else 400.0)
    mx = re.search(r'max-width:\s*([\d.]+)px', head)
    if mx and float(mx.group(1)) > 0 and w > 0:
        h, w = h * float(mx.group(1)) / w, float(mx.group(1))
    return w * 2.54 / 96, h * 2.54 / 96


def png_size_cm(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        return w * 2.54 / 96, h * 2.54 / 96
    return 12.0, 8.0


def fit(w, h, max_w, max_h):
    k = min(1.0, max_w / w if w else 1.0, max_h / h if h else 1.0)
    return round(w * k, 3), round(h * k, 3)


def _text(s):
    """Plain text -> ODF: runs of spaces as <text:s>, tabs as <text:tab/>."""
    out = []
    for part in re.split(r"(\t| {2,})", s):
        if part == "\t":
            out.append("<text:tab/>")
        elif part.startswith("  "):
            out.append(f' <text:s text:c="{len(part) - 1}"/>')
        else:
            out.append(escape(part))
    return "".join(out)


class Writer:
    """Collects the body, the automatic styles and the files beside content.xml (formulas, pictures)."""

    def __init__(self, math=None, diagrams=None, numbered=False, text_colour="#000000"):
        self.text_colour = text_colour
        self.math = math or {}
        self.diagrams = list(diagrams or [])
        self.numbered = numbered
        self.files = []            # (path, bytes or str, media type)
        self.auto = []             # automatic styles
        self.n_obj = self.n_pic = self.n_tab = self.n_list = 0
        self.n_mermaid = 0

    # ── inline ──
    def spans(self, sp):
        out = []
        for s in sp:
            k = s[0]
            if k == "t":
                out.append(_text(s[1]))
            elif k in ("b", "i", "s"):
                out.append(f'<text:span text:style-name="{k.upper()}">{self.spans(s[1])}</text:span>')
            elif k == "code":
                out.append(f'<text:span text:style-name="C">{_text(s[1])}</text:span>')
            elif k == "math":
                out.append(self.formula(s[1], False) or f'<text:span text:style-name="I">{escape(s[1])}</text:span>')
            elif k == "link":
                out.append(f'<text:a xlink:type="simple" xlink:href={quoteattr(s[2])}>'
                           f'<text:span text:style-name="Lk">{self.spans(s[1])}</text:span></text:a>')
            elif k == "br":
                out.append("<text:line-break/>")
        return "".join(out)

    def math_entry(self, tex, display):
        """What the page sent for a formula: "<math …>" or {"mathml", "w", "h"} (its size on the page in px)."""
        e = self.math.get(math_key(tex, display)) or self.math.get(math_key(tex, not display))
        if isinstance(e, str):
            return {"mathml": e}
        return e if isinstance(e, dict) else {}

    def formula(self, tex, display):
        mml = self.math_entry(tex, display).get("mathml")
        if not mml:
            return None
        m = re.search(r"<math[\s>].*?</math>", mml, re.S)
        if not m:
            return None
        mml = m.group(0)
        if "xmlns=" not in mml[:200]:
            mml = mml.replace("<math", '<math xmlns="http://www.w3.org/1998/Math/MathML"', 1)
        if display:
            mml = re.sub(r'\sdisplay="[^"]*"', "", mml, count=1).replace("<math", '<math display="block"', 1)
        # the theme's text colour (a formula object does not take the page's styles)
        inner = re.sub(r"^(<math[^>]*>)(.*)(</math>)$", lambda m: f'{m.group(1)}<mstyle mathcolor="{self.text_colour}">'
                       f"{m.group(2)}</mstyle>{m.group(3)}", mml, flags=re.S)
        self.n_obj += 1
        name = f"Object {self.n_obj}"
        self.files.append((f"{name}/content.xml", '<?xml version="1.0" encoding="UTF-8"?>\n' + inner, "text/xml"))
        self.files.append((f"{name}/", None, "application/vnd.oasis.opendocument.formula"))
        # no size: LibreOffice lays the formula out itself when it opens the document (a guessed size stretches it)
        return (f'<draw:frame draw:style-name="{"fd" if display else "fm"}" draw:name="{name}" '
                f'text:anchor-type="as-char" draw:z-index="0">'
                f'<draw:object xlink:href="./{name}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
                f'<svg:title>{escape(tex)}</svg:title></draw:frame>')

    def picture(self, data, max_w=TEXT_W, max_h=18.0, grow=1.0):
        """An SVG string or a PNG data URL -> an as-char image frame (or None)."""
        if not data:
            return None
        self.n_pic += 1
        if data.startswith("data:image/png;base64,"):
            raw = base64.b64decode(data.split(",", 1)[1])
            path, mt = f"Pictures/diagram{self.n_pic}.png", "image/png"
            w, h = png_size_cm(raw)
        elif "<svg" in data[:2000]:
            raw = data[data.index("<svg"):].encode("utf-8")
            path, mt = f"Pictures/diagram{self.n_pic}.svg", "image/svg+xml"
            w, h = svg_size_cm(data)
        else:
            return None
        self.files.append((path, raw, mt))
        k = min(grow, max_w / w if w else 1.0, max_h / h if h else 1.0)    # grow up to `grow`, never past the room
        w, h = round(w * k, 3), round(h * k, 3)
        return (f'<draw:frame draw:style-name="fi" draw:name="Diagram {self.n_pic}" text:anchor-type="as-char" '
                f'svg:width="{w}cm" svg:height="{h}cm" draw:z-index="0"><draw:image xlink:href="{path}" '
                f'xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/></draw:frame>')

    # ── blocks ──
    def run(self, bl):
        title_at, self.level_map = outline(bl)
        out = []
        for i, b in enumerate(bl):
            if i == title_at:
                out.append(f'<text:p text:style-name="Title">{self.spans(inline(b["text"]))}</text:p>')
            else:
                out.append(self.block(b))
        return "".join(out)

    def block(self, b, para="Body"):
        k = b["k"]
        if k == "h":
            text = b["text"]
            if self.numbered:
                text = HEAD_NUMBER.sub("", text)
            lv = self.level_map.get(b["level"], min(b["level"], 6))
            return (f'<text:h text:style-name="Heading_20_{lv}" text:outline-level="{lv}">'
                    f'{self.spans(inline(text))}</text:h>')
        if k == "p":
            return f'<text:p text:style-name="{para}">{self.spans(para_spans(b["lines"]))}</text:p>'
        if k == "quote":
            return "".join(self.block(c, "Quote") if c["k"] == "p" else self.block(c) for c in b["children"])
        if k == "list":
            return self.list_xml(b)
        if k == "table":
            return self.table(b)
        if k == "code":
            lines = b["text"].split("\n")
            return f'<text:p text:style-name="Code">{"<text:line-break/>".join(_text(l) for l in lines)}</text:p>'
        if k == "math":
            f = self.formula(b["tex"], True)
            if f:
                return f'<text:p text:style-name="Figure">{f}</text:p>'
            return f'<text:p text:style-name="Code">{_text(b["tex"])}</text:p>'
        if k == "mermaid":
            data = self.diagrams[self.n_mermaid] if self.n_mermaid < len(self.diagrams) else None
            self.n_mermaid += 1
            pic = self.picture(data)
            if pic:
                return f'<text:p text:style-name="Figure">{pic}</text:p>'
            lines = b["src"].split("\n")
            return f'<text:p text:style-name="Code">{"<text:line-break/>".join(_text(l) for l in lines)}</text:p>'
        if k == "hr":
            return '<text:p text:style-name="Rule"/>'
        return ""

    def _list_kinds(self, b, depth=0, kinds=None):
        """The kind of each nesting level (bullet / number), from the first list met at that depth."""
        kinds = kinds if kinds is not None else {}
        kinds.setdefault(depth, b["ordered"])
        for it in b["items"]:
            for c in it["children"]:
                if c["k"] == "list":
                    self._list_kinds(c, depth + 1, kinds)
        return kinds

    def list_xml(self, b, depth=0, style=None):
        if style is None:
            self.n_list += 1
            style = f"L{self.n_list}"
            kinds = self._list_kinds(b)
            lv = []
            for d in range(10):
                ind = 0.6 * (d + 1)
                props = ('<style:list-level-properties text:list-level-position-and-space-mode="label-alignment">'
                         f'<style:list-level-label-alignment text:label-followed-by="listtab" '
                         f'text:list-tab-stop-position="{ind:.1f}cm" fo:text-indent="-0.5cm" '
                         f'fo:margin-left="{ind:.1f}cm"/></style:list-level-properties>')
                if kinds.get(d, kinds.get(min(d, max(kinds)), False)):
                    fmt, suf = NUM_FORMATS[d % len(NUM_FORMATS)]
                    lv.append(f'<text:list-level-style-number text:level="{d + 1}" style:num-format="{fmt}" '
                              f'style:num-suffix="{suf}">{props}</text:list-level-style-number>')
                else:
                    lv.append(f'<text:list-level-style-bullet text:level="{d + 1}" '
                              f'text:bullet-char="{BULLETS[d % len(BULLETS)]}">{props}'
                              f'<style:text-properties fo:color="{{{{ACCENT}}}}"/></text:list-level-style-bullet>')
            self.auto.append(f'<text:list-style style:name="{style}">{"".join(lv)}</text:list-style>')
        items = []
        for n, it in enumerate(b["items"]):
            start = f' text:start-value="{b["start"]}"' if n == 0 and b["ordered"] and b["start"] != 1 else ""
            inner = [f'<text:p text:style-name="ListText">{self.spans(inline(it["text"]))}</text:p>']
            for c in it["children"]:
                if c["k"] == "list":
                    inner.append(self.list_xml(c, depth + 1, style))
                elif c["k"] in ("p", "code"):
                    inner.append(self.block(c, "ListText"))
                elif c["k"] == "table":           # no table inside a list item in ODF: its rows as lines
                    rows = [" | ".join(r) for r in [c["head"]] + c["rows"]]
                    inner.append(f'<text:p text:style-name="ListText">'
                                 f'{"<text:line-break/>".join(self.spans(inline(r)) for r in rows)}</text:p>')
                else:
                    x = self.block(c, "ListText")
                    if x.startswith("<text:p") or x.startswith("<text:h"):
                        inner.append(x.replace("<text:h ", "<text:p ").replace("</text:h>", "</text:p>"))
            items.append(f'<text:list-item{start}>{"".join(inner)}</text:list-item>')
        attr = f' text:style-name="{style}"' if depth == 0 else ""
        return f'<text:list{attr}>{"".join(items)}</text:list>'

    def table(self, b):
        self.n_tab += 1
        name = f"Table{self.n_tab}"
        ncol = len(b["head"])
        lens = [max([len(plain(inline(b["head"][c])))] + [len(plain(inline(r[c]))) for r in b["rows"]]) for c in range(ncol)]
        # by the square root of the longest cell: a short column (a year, a number) still gets room
        lens = [min(max(l, 6), 80) ** 0.5 for l in lens]
        tot = sum(lens) or 1
        widths = [TEXT_W * l / tot for l in lens]
        st = [f'<style:style style:name="{name}" style:family="table"><style:table-properties '
              f'style:width="{TEXT_W}cm" table:align="margins" fo:margin-top="0.1cm" fo:margin-bottom="0.3cm"/></style:style>']
        for c, w in enumerate(widths):
            st.append(f'<style:style style:name="{name}.C{c}" style:family="table-column">'
                      f'<style:table-column-properties style:column-width="{w:.2f}cm"/></style:style>')
        for kind, bg in (("H", "{{SURFACE}}"), ("D", "transparent")):
            st.append(f'<style:style style:name="{name}.{kind}" style:family="table-cell"><style:table-cell-properties '
                      f'fo:padding="0.08cm" fo:border="0.5pt solid {{{{BORDER}}}}" fo:background-color="{bg}"/></style:style>')
        for a in ("center", "right"):
            st.append(f'<style:style style:name="{name}.{a}" style:family="paragraph" style:parent-style-name="TableText">'
                      f'<style:paragraph-properties fo:text-align="{"center" if a == "center" else "end"}"/></style:style>')
            st.append(f'<style:style style:name="{name}.h{a}" style:family="paragraph" style:parent-style-name="TableHead">'
                      f'<style:paragraph-properties fo:text-align="{"center" if a == "center" else "end"}"/></style:style>')
        self.auto.extend(st)

        def pstyle(c, head):
            a = b["align"][c] if c < len(b["align"]) else "left"
            if a == "left":
                return "TableHead" if head else "TableText"
            return f"{name}.h{a}" if head else f"{name}.{a}"

        def row(cells, head):
            kind = "H" if head else "D"
            return "<table:table-row>" + "".join(
                f'<table:table-cell table:style-name="{name}.{kind}" office:value-type="string">'
                f'<text:p text:style-name="{pstyle(c, head)}">{self.spans(inline(cells[c]))}</text:p></table:table-cell>'
                for c in range(ncol)) + "</table:table-row>"
        cols = "".join(f'<table:table-column table:style-name="{name}.C{c}"/>' for c in range(ncol))
        return (f'<table:table table:name="{name}" table:style-name="{name}">{cols}'
                f'<table:table-header-rows>{row(b["head"], True)}</table:table-header-rows>'
                + "".join(row(r, False) for r in b["rows"]) + "</table:table>")


def manifest(kind, files):
    entries = [f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{kind}"/>',
               '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>',
               '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>']
    for path, _, mt in files:
        entries.append(f'<manifest:file-entry manifest:full-path="{escape(path)}" manifest:media-type="{mt}"/>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<manifest:manifest '
            'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
            + "".join(entries) + "</manifest:manifest>")


def pack(kind, styles, content, files, path=None):
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), kind, compress_type=zipfile.ZIP_STORED)   # first, not compressed
        z.writestr("META-INF/manifest.xml", manifest(kind, files), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("styles.xml", styles, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("content.xml", content, compress_type=zipfile.ZIP_DEFLATED)
        for p, data, _ in files:
            if data is not None:
                z.writestr(p, data, compress_type=zipfile.ZIP_DEFLATED)
    data = buf.getvalue()
    if path:
        with open(path, "wb") as f:
            f.write(data)
    return data


def write_odt(md, path=None, theme="strict", numbered=False, math=None, diagrams=None):
    """markdown -> .odt bytes (and the file, when a path is given)."""
    w = Writer(math, diagrams, numbered, colours(theme)["TEXT"])
    body = w.run(blocks(md))
    content = (f'<?xml version="1.0" encoding="UTF-8"?>\n<office:document-content {NS}>{FONTS}'
               f'<office:automatic-styles>{TEXT_STYLES}{"".join(w.auto)}</office:automatic-styles>'
               f'<office:body><office:text>{body}</office:text></office:body></office:document-content>')
    return pack("application/vnd.oasis.opendocument.text", paint(styles_xml(numbered), theme),
                paint(content, theme), w.files, path)
