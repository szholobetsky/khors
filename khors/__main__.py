"""khors export doc.md [--odt] [--odp] [--html] [--theme NAME] [--numbered]  -> doc.odt / .odp / .html beside it
khors themes                                                     -> the themes, your folder, the files not read

From the console formulas and diagrams stay as text in the .odt / .odp (they are drawn by the page: KaTeX,
mermaid); the .html then loads KaTeX and mermaid from the CDN and draws them when opened."""
import argparse
import os
import sys

from . import html, odp, odt, themes


def main(argv=None):
    ap = argparse.ArgumentParser(prog="khors")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="markdown -> .odt / .odp / .html beside it")
    e.add_argument("md")
    e.add_argument("--odt", action="store_true")
    e.add_argument("--odp", action="store_true")
    e.add_argument("--html", action="store_true")
    e.add_argument("--theme", default="strict")
    e.add_argument("--numbered", action="store_true", help="number the headings")
    sub.add_parser("themes", help="list the themes")
    a = ap.parse_args(argv)
    if a.cmd == "themes":
        data = themes.listing()
        for th in data["themes"]:
            print(f"{th['name']:12} {'own ' if th['own'] else '    '}{themes.about_text(th['about'])}")
        print(f"\nyour own themes: {data['folder']}")
        for p in data["problems"]:
            print(f"not read: {p['file']}: {p['error']}")
        return 0
    if a.theme not in themes.names():
        print(f"no theme {a.theme!r}; see: khors themes", file=sys.stderr)
        return 2
    text = open(a.md, encoding="utf-8-sig").read()
    base = os.path.splitext(a.md)[0]
    for fmt in [f for f in ("odt", "odp", "html") if getattr(a, f)] or ["odt"]:
        make = {"odt": odt.write_odt, "odp": odp.write_odp, "html": html.write_html}[fmt]
        make(text, f"{base}.{fmt}", theme=a.theme, numbered=a.numbered)
        print(f"{base}.{fmt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
