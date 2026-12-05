"""khors — document themes, one JSON file per theme.

Built in: khors/themes/*.json — the 8 colour schemes of vyrii / alkonost (their ui/themes/*.css) + strict and paper.
Your own: ~/.khors/themes/*.json ($KHORS_HOME/themes) — copy a built-in file there under a new name, change the
colours; it is in the list at once (the folder is read every time). A file of your own with a built-in's name
replaces it. A file that does not read (bad JSON, a colour not #RRGGBB) is left out and reported by `problems()`.

A theme file: {"about": "a line people read", "bg", "surface", "text", "muted", "accent", "on_accent", "border":
"#RRGGBB", "font": "Liberation Sans"}; only bg, text and accent are required (the rest follow from them).
"about" may also be {"en": "...", "uk": "...", ...}: the page shows the line in its language (else English).
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
BUILTIN = os.path.join(HERE, "themes")
COLOUR = re.compile(r"^#[0-9A-Fa-f]{6}$")
NAME = re.compile(r"^[\w][\w .-]{0,60}$")
REQUIRED = ("bg", "text", "accent")


def user_dir():
    home = os.environ.get("KHORS_HOME") or os.path.join(os.path.expanduser("~"), ".khors")
    return os.path.join(home, "themes")


def _read(path):
    t = json.load(open(path, encoding="utf-8-sig"))
    if not isinstance(t, dict):
        raise ValueError("not an object")
    for k in REQUIRED:
        if not COLOUR.match(str(t.get(k, ""))):
            raise ValueError(f'"{k}" must be a colour like #1F3A5F')
    for k in ("surface", "muted", "on_accent", "border"):
        if k in t and not COLOUR.match(str(t[k])):
            raise ValueError(f'"{k}" must be a colour like #1F3A5F')
    t.setdefault("surface", t["bg"])
    t.setdefault("muted", t["text"])
    t.setdefault("border", t["muted"])
    t.setdefault("on_accent", t["bg"])
    t["font"] = str(t.get("font") or "Liberation Sans")
    if not re.match(r"^[\w .-]{1,60}$", t["font"]):
        raise ValueError('"font" must be a font name: letters, digits, spaces, - .')
    a = t.get("about") or ""
    if isinstance(a, dict):                              # {"en": "...", "uk": "..."}: the page picks its language
        t["about"] = {str(k)[:5]: str(v) for k, v in a.items() if v}
    else:
        t["about"] = str(a)
    return t


def about_text(about, lang="en"):
    """The line people read in one language: a plain string as it is; of {lang: text} the language asked, else
    English, else the first."""
    if not isinstance(about, dict):
        return about or ""
    return about.get(lang) or about.get("en") or next(iter(about.values()), "")


def _scan():
    themes, problems = {}, []
    for where, own in ((BUILTIN, False), (user_dir(), True)):
        if not os.path.isdir(where):
            continue
        for f in sorted(os.listdir(where)):
            name = f[:-5]
            if not f.endswith(".json") or f.startswith(".") or not NAME.match(name):
                continue
            try:
                t = _read(os.path.join(where, f))
            except Exception as e:                       # noqa: BLE001 — a person's file: say what is wrong
                problems.append({"file": os.path.join(where, f), "error": str(e)[:200]})
                continue
            t["own"] = own
            themes[name] = t
    return themes, problems


def load():
    return _scan()[0]


def problems():
    return _scan()[1]


def names():
    return list(load())


def lum(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def colours(name="strict", themes=None):
    themes = themes or load()
    t = themes.get(name) or themes.get("strict") or next(iter(themes.values()))
    on = t["on_accent"]
    if contrast(on, t["accent"]) < 4.5:      # the colour on the accent: the theme's own when readable
        on = max((t["bg"], t["text"], "#FFFFFF", "#000000"), key=lambda c: contrast(c, t["accent"]))
    return {"BG": t["bg"], "SURFACE": t["surface"], "TEXT": t["text"], "MUTED": t["muted"],
            "ACCENT": t["accent"], "ON": on, "BORDER": t["border"], "FONT": t["font"]}


def paint(xml, name="strict"):
    """Fill a template's marks {{BG}} {{TEXT}} … ({K} where an f-string has already halved the braces)."""
    vals = colours(name)
    return re.sub(r"\{\{?(BG|SURFACE|TEXT|MUTED|ACCENT|ON|BORDER|FONT)\}?\}", lambda m: vals[m.group(1)], xml)


def listing():
    """For a page's list: name, the line people read, three colours to show, built-in or own; and the files that
    did not read, so a person sees why their theme is missing."""
    themes, bad = _scan()
    return {"themes": [{"name": n, "about": t["about"], "bg": t["bg"], "text": t["text"], "accent": t["accent"],
                        "own": t["own"]} for n, t in themes.items()],
            "folder": user_dir(), "problems": bad}
