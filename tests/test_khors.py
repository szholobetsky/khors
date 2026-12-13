import io
import json
import zipfile
from xml.dom import minidom

import pytest
from flask import Flask

from khors import mdparse, odp, odt, themes
from khors import html as khtml
from khors.html import render
from khors.web import PathError, blueprint, resolve

DOC = """# Title of the doc

Intro with **bold**, *italic*, `code`, $x^2$ and a [link](https://example.org).

## 1. First

1. one
   - sub a
   - sub b
2. two

| A | B |
|---|--:|
| a | 1 |

$$
\\frac{a}{b}
$$

```mermaid
graph TD; A-->B
```

## Second
> quoted

```python
x = 1
```
"""


def parts(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert names[0] == "mimetype" and z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
    for n in names:
        if n.endswith(".xml"):
            minidom.parseString(z.read(n))          # every XML part is well formed
    return z


def test_blocks_kinds_and_lines():
    bl = mdparse.blocks(DOC)
    kinds = [b["k"] for b in bl]
    assert kinds == ["h", "p", "h", "list", "table", "math", "mermaid", "h", "quote", "code"]
    lst = bl[3]
    assert lst["ordered"] and lst["items"][0]["children"][0]["items"][1]["text"] == "sub b"
    assert bl[0]["line"] == 0 and bl[1]["line"] == 2
    assert bl[4]["align"] == ["left", "right"]


def test_inline_spans():
    sp = mdparse.inline("**bold *it*** and $a+b$ and `x|y` [t](u)")
    assert sp[0] == ("b", [("t", "bold "), ("i", [("t", "it")])])
    assert ("math", "a+b") in sp and ("code", "x|y") in sp
    assert ("link", [("t", "t")], "u") in sp
    assert mdparse.inline("costs $5 and $6") == [("t", "costs $5 and $6")]


def test_scan_lists_what_the_page_draws():
    sc = mdparse.scan(DOC)
    assert {"tex": "x^2", "display": False} in sc["math"]
    assert {"tex": "\\frac{a}{b}", "display": True} in sc["math"]
    assert sc["mermaid"] == ["graph TD; A-->B"]


def test_outline_title_and_levels():
    title_at, levels = mdparse.outline(mdparse.blocks(DOC))
    assert title_at == 0 and levels == {2: 1}
    assert mdparse.outline(mdparse.blocks("## a\n\n## b"))[0] is None


def test_odt_parts_formula_and_picture():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><rect width="10" height="10"/></svg>'
    math = {mdparse.math_key("\\frac{a}{b}", True): {"mathml": "<math><mfrac><mi>a</mi><mi>b</mi></mfrac></math>",
                                                       "w": 20, "h": 30}}
    z = parts(odt.write_odt(DOC, theme="dark", numbered=True, math=math, diagrams=[svg]))
    names = z.namelist()
    assert "Object 1/content.xml" in names and "Pictures/diagram1.svg" in names
    content = z.read("content.xml").decode()
    assert 'text:outline-level="1"' in content and "1. First" not in content      # the typed number dropped
    assert "Title of the doc" in content and "x^2" in content                     # inline TeX kept as text
    assert 'mathcolor="#e6edf3"' in z.read("Object 1/content.xml").decode()       # the theme's text colour
    manifest = z.read("META-INF/manifest.xml").decode()
    assert "Object 1/" in manifest and "image/svg+xml" in manifest


def test_odt_without_drawings_keeps_sources():
    content = parts(odt.write_odt(DOC)).read("content.xml").decode()
    assert "graph TD; A--&gt;B" in content and "\\frac{a}{b}" in content


def test_odp_deck():
    title, slides = odp.deck(DOC)
    assert title["title"] == "Title of the doc" and [s["title"] for s in slides] == ["1. First", "Second"]
    z = parts(odp.write_odp(DOC, theme="summer"))
    assert z.read("content.xml").decode().count("<draw:page ") == 3
    assert odp.measure(DOC)["slides"] == 2


def test_html_preview_numbering():
    h = render(DOC, numbered=True)
    assert 'class="kh-title"' in h and "<h2>1. First</h2>" in h and "<h2>2. Second</h2>" in h
    assert "<script" not in render("<script>alert(1)</script>")


def test_themes_own_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("KHORS_HOME", str(tmp_path))
    d = tmp_path / "themes"
    d.mkdir()
    own = json.load(open(themes.os.path.join(themes.BUILTIN, "paper.json"), encoding="utf-8"))
    own["accent"] = "#AA0000"
    (d / "mine.json").write_text(json.dumps(own), encoding="utf-8")
    (d / "broken.json").write_text('{"bg": "red"}', encoding="utf-8")
    data = themes.listing()
    names = [t["name"] for t in data["themes"]]
    assert "mine" in names and "broken" not in names and "strict" in names
    assert [p for p in data["problems"] if p["file"].endswith("broken.json")]
    assert themes.colours("mine")["ACCENT"] == "#AA0000"
    (d / "strict.json").write_text(json.dumps({"bg": "#000000", "text": "#FFFFFF", "accent": "#00FF00"}), encoding="utf-8")
    assert themes.colours("strict")["ACCENT"] == "#00FF00"            # your own replaces a built-in


LANGS = ("en", "uk", "de", "fr", "es", "pt")                        # vyrii's and alkonost's languages


def test_theme_lines_in_every_language(tmp_path, monkeypatch):
    monkeypatch.setenv("KHORS_HOME", str(tmp_path))                 # the built-ins only
    for th in themes.listing()["themes"]:
        assert isinstance(th["about"], dict) and all(th["about"].get(l) for l in LANGS), th["name"]
    assert themes.about_text("plain line", "uk") == "plain line"      # a person's own theme: a plain string
    assert themes.about_text({"en": "a", "uk": "б"}, "uk") == "б"
    assert themes.about_text({"en": "a", "uk": "б"}, "de") == "a"     # else English
    assert themes.about_text({"uk": "б"}, "de") == "б"
    assert themes.about_text("", "en") == ""


def test_page_strings_in_every_language():
    import re
    js = open(themes.os.path.join(themes.os.path.dirname(themes.__file__), "static", "khors.js"), encoding="utf-8").read()
    table = js[js.index("const L = {"):js.index("\n  };", js.index("const L = {"))]
    keys = {}
    for m in re.finditer(r"\n    (\w\w): \{(.*?)\n    \},", table, re.S):
        keys[m.group(1)] = set(re.findall(r"(\w+): \"", m.group(2)))
    assert set(keys) == set(LANGS)
    for lang in LANGS:
        assert keys[lang] == keys["en"], (lang, keys["en"] ^ keys[lang])
    # every key the drawer relabels on a language change is in the table
    used = set(re.findall(r'data-kt[tp]?="(\w+)"', js)) - {"el_"}
    assert used and used <= keys["en"]


def test_resolve_refuses(tmp_path):
    for bad in ["../x.md", "/etc/x.md", ".git/x.md", "a/.hidden.md", "", "C:/x.md"]:
        with pytest.raises(PathError):
            resolve(tmp_path, bad)
    assert resolve(tmp_path, "docs/a.md") == tmp_path.resolve() / "docs" / "a.md"


@pytest.fixture
def client(tmp_path):
    app = Flask(__name__)
    app.register_blueprint(blueprint(tmp_path, writable=lambda p: p.name != "config.md"))
    return app.test_client(), tmp_path


def test_html_drawn_is_standalone():
    math = {mdparse.math_key("x^2", False): {"mathml": '<span class="katex"><math><mi>x</mi></math></span>', "w": 9, "h": 9},
            mdparse.math_key("\\frac{a}{b}", True): '<math display="inline"><mfrac><mi>a</mi><mi>b</mi></mfrac></math>'}
    svg = '<svg viewBox="0 0 10 10" onload="alert(1)"><script>alert(2)</script><foreignObject><b>x</b></foreignObject><text>A</text></svg>'
    h = khtml.document(DOC, theme="paper", numbered=True, math=math, diagrams=[svg])
    assert h.startswith("<!DOCTYPE html>") and "<title>Title of the doc</title>" in h
    assert '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>' in h
    assert '<math display="block" xmlns=' in h and "<mfrac>" in h
    assert '<div class="kh-diagram"><svg viewBox="0 0 10 10"><text>A</text></svg></div>' in h
    assert "<table" in h and "<script" not in h and "cdn.jsdelivr" not in h and "Liberation Serif" in h
    assert "1. First" in h and "data-line" not in h


def test_html_undrawn_loads_cdn(tmp_path):
    out = tmp_path / "a.html"
    blob = khtml.write_html(DOC, str(out))
    h = out.read_text(encoding="utf-8")
    assert blob.decode("utf-8") == h
    assert 'class="kh-math" data-display="0" data-tex="x^2"' in h and '<pre class="mermaid">graph TD; A--&gt;B</pre>' in h
    assert "katex.min.js" in h and "mermaid.min.js" in h
    assert "mermaid" not in khtml.document("# T\n\n$y$\n") .split("</main>")[1]


def test_doc_overwrite_check(client):
    c, root = client
    assert c.post("/khors/doc", json={"path": "n.md", "text": "one", "base": ""}).status_code == 200   # a new file
    v1 = c.get("/khors/doc?path=n.md").get_json()["version"]
    r = c.post("/khors/doc", json={"path": "n.md", "text": "two", "base": v1}).get_json()
    v2 = r["version"]
    assert v2 and v2 != v1 and (root / "n.md").read_text() == "two"
    (root / "n.md").write_text("from elsewhere")                                   # another tab / program
    r = c.post("/khors/doc", json={"path": "n.md", "text": "three", "base": v2})
    assert r.status_code == 409 and r.get_json()["conflict"] == "changed"
    assert (root / "n.md").read_text() == "from elsewhere"
    r = c.post("/khors/doc", json={"path": "n.md", "text": "x", "base": ""})       # path typed onto an existing file
    assert r.status_code == 409 and r.get_json()["conflict"] == "exists"
    (root / "n.md").unlink()
    r = c.post("/khors/doc", json={"path": "n.md", "text": "x", "base": v2})
    assert r.status_code == 409 and r.get_json()["conflict"] == "gone"
    assert c.post("/khors/doc", json={"path": "n.md", "text": "forced"}).status_code == 200      # Overwrite: no base
    assert c.post("/khors/doc", json={"path": "n.md", "text": "x", "base": 5}).status_code == 400


def test_blueprint_doc_and_export(client):
    c, root = client
    assert c.post("/khors/doc", json={"path": "docs/a.md", "text": DOC}).get_json()["path"] == "docs/a.md"
    assert c.get("/khors/doc?path=docs/a.md").get_json()["text"] == DOC
    assert c.get("/khors/doc?path=docs/none.md").status_code == 404
    assert c.post("/khors/doc", json={"path": "config.md", "text": "x"}).status_code == 400   # the host's rule
    assert c.post("/khors/doc", json={"path": "a.exe", "text": "x"}).status_code == 400
    r = c.post("/khors/export", json={"path": "docs/a.md", "text": DOC, "format": "odt", "theme": "paper"}).get_json()
    assert r["saved"] == "docs/a.odt" and (root / "docs" / "a.odt").is_file()
    assert c.get(r["download"]).status_code == 200
    r = c.post("/khors/export", json={"text": DOC, "format": "odp"})
    assert r.status_code == 200 and r.mimetype == "application/vnd.oasis.opendocument.presentation"
    assert c.post("/khors/export", json={"text": DOC, "format": "odp", "theme": "nope"}).status_code == 400
    r = c.post("/khors/export", json={"path": "docs/a.md", "text": DOC, "format": "html", "theme": "dark"}).get_json()
    assert r["saved"] == "docs/a.html" and "<table" in (root / "docs" / "a.html").read_text(encoding="utf-8")
    assert c.get(r["download"]).status_code == 200
    r = c.post("/khors/export", json={"text": DOC, "format": "html", "name": "x"})
    assert r.status_code == 200 and r.mimetype == "text/html" and b"<main>" in r.data
    assert c.post("/khors/export", json={"text": DOC, "format": "pdf"}).status_code == 400
    assert "kh-title" in c.post("/khors/preview", json={"text": DOC}).get_json()["html"]
    assert c.post("/khors/scan", json={"text": DOC}).get_json()["mermaid"] == ["graph TD; A-->B"]
    assert c.get("/khors/themes").get_json()["themes"]
    assert c.get("/khors/static/khors.js").status_code == 200
    assert c.get("/khors/").status_code == 200


# ── step 2: the model writes one piece ──

from khors import assist  # noqa: E402

PLAN = """# Talk plan

## 1. Intro
First sentence of the intro. Second sentence here.

## 2. History
History starts here. It goes on.

## 3. End
Bye.
"""


def test_context_insert_sees_plan_and_neighbours_only():
    pos = PLAN.index("## 2. History")
    ctx = assist.context(PLAN, pos, pos, "add a section on structuralism")
    user = ctx["messages"][1]["content"]
    assert ctx["mode"] == "insert" and ctx["where"] == "1. Intro"
    assert "1. Intro    <-- HERE" in user and "3. End" in user
    assert "Second sentence here." in user and "## 2. History" in user
    assert ctx["chars"] < 2000
    long = PLAN.replace("It goes on.", "It goes on. " + "More words here. " * 60)
    pos = long.index("## 2. History")
    assert "Bye." not in assist.context(long, pos, pos, "x")["messages"][1]["content"]   # the far text is not shown


def test_context_rewrite_and_limits():
    s = PLAN.index("History starts")
    e = PLAN.index("It goes on.") + len("It goes on.")
    ctx = assist.context(PLAN, s, e, "make it longer", chat=[{"role": "user", "content": "we talk about 1960s"},
                                                               {"role": "system", "content": "hidden"}])
    user = ctx["messages"][1]["content"]
    assert ctx["mode"] == "rewrite" and "THE SELECTED TEXT:\n<<<\nHistory starts here. It goes on.\n>>>" in user
    assert "we talk about 1960s" in user and "hidden" not in user
    with pytest.raises(ValueError):
        assist.context(PLAN, 0, 0, "  ")
    with pytest.raises(ValueError):
        assist.context("x" * 7000, 0, 7000, "shorter")


def test_clean_answer():
    assert assist.clean("```markdown\n## A\ntext\n```") == "## A\ntext"
    assert assist.clean("Here is the new text:\nHello.") == "Hello."
    assert assist.clean("<think>hm</think>\nHello.") == "Hello."
    assert assist.clean("a\n```py\nx\n```\nb") == "a\n```py\nx\n```\nb"


def test_generate_streams_through_the_hosts_chat(tmp_path):
    seen = {}

    def fake_chat(messages, model):
        seen["model"], seen["messages"] = model, messages
        yield "New "
        yield "text."
    app = Flask(__name__)
    app.register_blueprint(blueprint(tmp_path, chat=fake_chat, models=lambda: ["m1", "m2"], default_model=lambda: "m2"))
    c = app.test_client()
    assert c.get("/khors/models").get_json() == {"models": ["m1", "m2"], "default": "m2", "host": ""}
    r = c.post("/khors/generate", json={"text": PLAN, "start": 5, "end": 5, "request": "say hi", "model": "m1"})
    lines = [json.loads(x) for x in r.get_data(as_text=True).splitlines()]
    assert lines[0]["meta"]["mode"] == "insert" and "".join(x.get("t", "") for x in lines) == "New text."
    assert lines[-1] == {"done": True} and seen["model"] == "m1"
    assert c.post("/khors/generate", json={"text": PLAN, "request": "x"}).status_code == 400          # no model


def test_typed_host(tmp_path, monkeypatch):
    """A host typed in the drawer: checked, its models and its chat through khors's own Ollama client;
    empty: the host app's own."""
    from flask import Flask
    from khors import assist, web
    seen = {}
    monkeypatch.setattr(assist, "ollama_models", lambda host=None: seen.setdefault("models", host) and ["m-there"])

    def fake_chat(messages, model, num_ctx=4096, host=None, think=False, num_predict=None, info=None):
        seen["opts"] = (num_ctx, num_predict)
        seen["chat"] = (model, host)
        yield "ok"
    monkeypatch.setattr(assist, "ollama_chat", fake_chat)
    app = Flask(__name__)
    app.register_blueprint(web.blueprint(tmp_path, chat=lambda m, model: iter(["own"]), models=lambda: ["own-m"],
                                         default_host=lambda: "http://app-host:11434"))
    c = app.test_client()
    r = c.get("/khors/models").get_json()
    assert r["models"] == ["own-m"] and r["host"] == "http://app-host:11434"
    r = c.get("/khors/models?host=10.0.0.5:11434").get_json()
    assert r["models"] == ["m-there"] and seen["models"] == "10.0.0.5:11434"
    for bad in ("file:///etc", "http://a/b?x=1", "openai://x:1", "a b"):
        assert c.get("/khors/models", query_string={"host": bad}).status_code == 400
    out = c.post("/khors/generate", json={"text": "# A\n\n", "start": 5, "end": 5, "request": "x", "model": "m-there",
                                          "host": "http://10.0.0.5:11434"}).get_data(as_text=True)
    assert '"t": "ok"' in out and seen["chat"] == ("m-there", "http://10.0.0.5:11434")
    assert seen["opts"] == (4096, None)                       # nothing given: 4096, the model's own limit
    c.post("/khors/generate", json={"text": "# A\n\n", "start": 5, "end": 5, "request": "x", "model": "m-there",
                                    "host": "10.0.0.5:11434", "think": True, "num_predict": "900"}).get_data()
    assert seen["opts"] == (8192, 900)                        # thinking: 8192; a limit given is kept
    out = c.post("/khors/generate", json={"text": "# A\n\n", "start": 5, "end": 5, "request": "x",
                                          "model": "own-m"}).get_data(as_text=True)
    assert '"t": "own"' in out


def test_thinking_streams_apart(tmp_path):
    """<think>…</think> from the host's chat (tags as pieces or cut inside the text) comes as "think" events;
    the "t" events hold only the answer; `think` reaches a chat that takes it."""
    from flask import Flask
    from khors import web
    got = {}

    def chat(messages, model, think=False):
        got["think"] = think
        yield from ["<thi", "nk>let me ", "see</th", "ink>", "Answer."]
    app = Flask(__name__)
    app.register_blueprint(web.blueprint(tmp_path, chat=chat, models=lambda: ["m"]))
    out = app.test_client().post("/khors/generate", json={"text": "# A\n\n", "start": 5, "end": 5, "request": "x",
                                                         "model": "m", "think": True}).get_data(as_text=True)
    events = [json.loads(line) for line in out.splitlines() if line.strip()]
    assert "".join(e.get("think", "") for e in events) == "let me see"
    assert "".join(e.get("t", "") for e in events) == "Answer."
    assert got["think"] is True
