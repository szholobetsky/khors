"""khors — the Flask Blueprint a host mounts (vyrii, alkonost): no port, no password, no netguard of its own — the
host's app, its auth and its network guard (concepts/DOCUMENT_EDITOR.md: the author's decision 2).

    from khors.web import blueprint
    app.register_blueprint(blueprint(root=Path.home() / ".vyrii", writable=my_rule))

Routes (under url_prefix, default /khors):
  GET  /                  the editor alone (?path=doc.md) — the drawer full width, for a link from Files
  GET  /static/<file>     khors.js, khors.css
  GET  /themes            the themes (built in + ~/.khors/themes), the folder of your own, the files that did not read
  POST /preview           {text, numbered} -> {html}          (the same parser as the export)
  POST /scan              {text} -> {math: [{tex, display}], mermaid: [src]}   (what the page must draw first)
  GET  /doc?path=         -> {path, text, version}         (version: a hash of the file's bytes)
  POST /doc               {path, text, base?} -> {path, version}   (only .md / .markdown / .txt)
                          base = the version the page opened ("" = it expected no file there): the file on disk
                          is another now (another tab, another program, another file under that name) -> 409
                          {error, conflict: "changed" | "exists" | "gone", version}, nothing written;
                          no base -> written as it is (Overwrite)
  POST /export            {text, format: odt|odp|html, theme, numbered, math, diagrams, path?}
                          path given -> written beside it (doc.md -> doc.odt / doc.html) -> {saved, download}; else the file
  GET  /download?path=    an .odt / .odp / .html / .md under the root
  GET  /models            {models, default}                   (the host's `models()`, else Ollama's list)
  POST /generate          {text, start, end, request, model, chat?} -> NDJSON lines:
                          {"meta": {mode, chars, where, selection}} {"t": piece}… {"done": true} | {"error"}
                          (khors.assist builds the short context; the host's `chat(messages, model)` streams)

Paths are relative to `root`; never outside it, never through a dot folder or file, never a link out.
`writable(path)` (a host's rule, e.g. vyrii's own state files) may refuse a write.
`chat(messages, model)` -> an iterator of text pieces, `models()` -> [name], `default_model()` -> name: the host's
way to its models (vyrii: its backends and queue); without them khors talks to Ollama on this machine.
"""
import hashlib
import inspect
import io
import threading
import json
import re
import os
from pathlib import Path

from flask import Blueprint, Response, abort, jsonify, request, send_file, stream_with_context, url_for
from werkzeug.exceptions import HTTPException

from . import assist as _assist
from . import html as _html
from . import odp as _odp
from . import odt as _odt
from . import themes as _themes
from .mdparse import scan as _scan

TEXT_EXT = (".md", ".markdown", ".txt")
EXPORT_EXT = (".odt", ".odp", ".html")
MAX_TEXT = 4 * 1024 * 1024
MAX_PICTURE = 8 * 1024 * 1024
HERE = Path(__file__).resolve().parent


class PathError(ValueError):
    pass


def version_of(p):
    """A file's version for the overwrite check: a hash of its bytes ("" = no file)."""
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    except FileNotFoundError:
        return ""


def resolve(root, rel):
    """A path from the page -> an absolute path under root (it need not exist)."""
    root = Path(root).resolve()
    rel = str(rel or "").replace("\\", "/").strip()
    if not rel or rel.startswith("/") or ":" in rel.split("/")[0]:
        raise PathError("a path inside the documents folder is needed")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." or p.startswith(".") for p in parts):
        raise PathError("no '..' and no dot folders or files")
    p = root.joinpath(*parts)
    real = p.resolve()
    try:
        real.relative_to(root)
    except ValueError:
        raise PathError("outside the documents folder") from None
    return p


NL = chr(10)


HOST_RE = re.compile(r"^(https?://)?[A-Za-z0-9._\-]+(:\d{1,5})?/?$|^(https?://)?\[[0-9A-Fa-f:.]+\](:\d{1,5})?/?$")


def _int(v, lo, hi):
    """A number from the drawer, or None when empty / not a number; held inside [lo, hi]."""
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    return max(lo, min(hi, n)) if n > 0 else None


def check_host(h):
    """An Ollama address typed in the drawer: a name or an address with a port, http(s) only — no path, no
    query, no other scheme. Empty = the host app's own models."""
    h = str(h or "").strip()
    if h and not HOST_RE.match(h):
        abort(400, "host: an address like 127.0.0.1:11434 or http://name:11434")
    return h.rstrip("/")


def blueprint(root, writable=None, url_prefix="/khors", name="khors", chat=None, models=None, default_model=None,
              default_host=None):
    root = Path(root)
    bp = Blueprint(name, __name__, static_folder=str(HERE / "static"), static_url_path="/static",
                   url_prefix=url_prefix)

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, "a JSON object is expected")
        return data

    def text_of(data):
        t = data.get("text", "")
        if not isinstance(t, str):
            abort(400, "text must be a string")
        if len(t) > MAX_TEXT:
            abort(413, "the text is too long")
        return t

    def rel(p):
        return p.relative_to(Path(root).resolve()).as_posix()

    save_lock = threading.Lock()

    def check_write(p):
        if writable is not None and not writable(p):
            raise PathError("this file cannot be written here")

    @bp.errorhandler(PathError)
    def _path_error(e):
        return jsonify({"error": str(e)}), 400

    @bp.errorhandler(HTTPException)
    def _http_error(e):                       # abort(400, "why") -> {"error": "why"}: the page shows the reason
        return jsonify({"error": e.description}), e.code

    @bp.route("/")
    def page():
        return send_file(HERE / "static" / "editor.html")

    @bp.route("/themes")
    def themes():
        return jsonify(_themes.listing())

    @bp.route("/preview", methods=["POST"])
    def preview():
        data = body()
        return jsonify({"html": _html.render(text_of(data), bool(data.get("numbered")))})

    @bp.route("/scan", methods=["POST"])
    def scan():
        return jsonify(_scan(text_of(body())))

    @bp.route("/doc")
    def doc_get():
        p = resolve(root, request.args.get("path"))
        if p.suffix.lower() not in TEXT_EXT:
            raise PathError("only .md / .markdown / .txt open here")
        if not p.is_file():
            return jsonify({"error": "no such file"}), 404
        raw = p.read_bytes()
        return jsonify({"path": rel(p), "text": raw.decode("utf-8-sig", errors="replace"),
                        "version": hashlib.sha256(raw).hexdigest()[:16]})

    @bp.route("/doc", methods=["POST"])
    def doc_save():
        data = body()
        p = resolve(root, data.get("path"))
        if p.suffix.lower() not in TEXT_EXT:
            raise PathError("only .md / .markdown / .txt are saved here")
        check_write(p)
        text = text_of(data)
        base = data.get("base")
        if base is not None and not isinstance(base, str):
            abort(400, "base must be a string")
        with save_lock:                       # the check and the write together: two tabs saving at once
            if base is not None:
                now = version_of(p)
                if now != base:
                    kind = "exists" if not base else ("gone" if not now else "changed")
                    return jsonify({"error": "the file on disk is not the one opened here", "conflict": kind,
                                    "path": rel(p), "version": now}), 409
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".khors-tmp")
            tmp.write_text(text, encoding="utf-8", newline="")
            os.replace(tmp, p)
            return jsonify({"path": rel(p), "version": version_of(p)})

    @bp.route("/export", methods=["POST"])
    def export():
        data = body()
        text = text_of(data)
        fmt = data.get("format")
        if fmt not in ("odt", "odp", "html"):
            abort(400, "format: odt, odp or html")
        theme = str(data.get("theme") or "strict")
        if theme not in _themes.names():
            abort(400, "no such theme")
        math = data.get("math") or {}
        diagrams = data.get("diagrams") or []
        if not isinstance(math, dict) or not isinstance(diagrams, list):
            abort(400, "math: an object, diagrams: a list")
        diagrams = [d if isinstance(d, str) and len(d) <= MAX_PICTURE else None for d in diagrams]
        make = {"odt": _odt.write_odt, "odp": _odp.write_odp, "html": _html.write_html}[fmt]
        blob = make(text, None, theme=theme, numbered=bool(data.get("numbered")), math=math, diagrams=diagrams)
        mime = {"odt": "application/vnd.oasis.opendocument.text",
                "odp": "application/vnd.oasis.opendocument.presentation", "html": "text/html; charset=utf-8"}[fmt]
        if data.get("path"):
            src = resolve(root, data["path"])
            out = src.with_suffix("." + fmt)
            check_write(out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(blob)
            r = rel(out)
            return jsonify({"saved": r, "download": url_for(f"{name}.download", path=r), "bytes": len(blob)})
        return send_file(io.BytesIO(blob), mimetype=mime, as_attachment=True,
                         download_name=f"{data.get('name') or 'document'}.{fmt}")

    @bp.route("/download")
    def download():
        p = resolve(root, request.args.get("path"))
        if p.suffix.lower() not in EXPORT_EXT + TEXT_EXT or not p.is_file():
            return jsonify({"error": "no such file"}), 404
        return send_file(p, as_attachment=True, download_name=p.name)

    def own_host():
        """What the drawer shows as the host's default (a placeholder): the host app's, else khors's Ollama."""
        try:
            return (default_host() if default_host else "") or ("" if models else _assist.ollama_host())
        except Exception:                                        # noqa: BLE001
            return ""

    @bp.route("/models")
    def list_models():
        # a host typed in the drawer: that Ollama's models through khors's own client (as simargl's "Look
        # again"); empty: the host app's models (vyrii: its backends and queue; alkonost: its Settings)
        host = check_host(request.args.get("host"))
        try:
            names = list(_assist.ollama_models(host) if host else (models() if models else _assist.ollama_models()))
        except Exception as e:                                   # noqa: BLE001 — no model server: say so
            return jsonify({"models": [], "default": "", "host": own_host(), "error": str(e)[:200]})
        if host:
            return jsonify({"models": names, "default": names[0] if names else "", "host": own_host()})
        dflt = ""
        try:
            dflt = default_model() if default_model else ""
        except Exception:                                        # noqa: BLE001
            pass
        return jsonify({"models": names, "default": dflt or (names[0] if names else ""), "host": own_host()})

    @bp.route("/generate", methods=["POST"])
    def generate():
        data = body()
        text = text_of(data)
        model = str(data.get("model") or "")
        if not model:
            abort(400, "choose a model")
        try:
            ctx = _assist.context(text, int(data.get("start") or 0), int(data.get("end") or 0),
                                  str(data.get("request") or ""), data.get("chat") if isinstance(data.get("chat"), list) else None)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        host = check_host(data.get("host"))
        think = bool(data.get("think"))
        # what goes to the model is said, not inherited unseen: the drawer's Context / Answer max, else
        # 4096 (8192 when thinking — a thinking model fills a small context before it answers)
        num_ctx = _int(data.get("num_ctx"), 512, 262144) or (8192 if think else 4096)
        num_predict = _int(data.get("num_predict"), 1, 131072)
        info = {}
        if host:
            def talk(messages, m):
                return _assist.ollama_chat(messages, m, host=host, think=think, num_ctx=num_ctx,
                                           num_predict=num_predict, info=info)
        elif chat:
            def talk(messages, m):                     # a host's chat gets what it takes of these
                want = {"think": think, "num_ctx": num_ctx, "num_predict": num_predict}
                try:
                    params = inspect.signature(chat).parameters
                    kw = {k: v for k, v in want.items() if k in params}
                except (TypeError, ValueError):
                    kw = {}
                return chat(messages, m, **kw)
        else:
            def talk(messages, m):
                return _assist.ollama_chat(messages, m, think=think, num_ctx=num_ctx, num_predict=num_predict,
                                           info=info)

        def run():
            meta = {k: ctx[k] for k in ("mode", "chars", "where", "selection")}
            meta.update({"model": model, "num_ctx": num_ctx, "num_predict": num_predict, "think": think,
                         "host": host or own_host()})
            yield json.dumps({"meta": meta}) + NL
            try:
                split = _assist.ThinkSplit()                 # thinking apart: shown, never put into the document
                for piece in talk(ctx["messages"], model):
                    for kind, txt in split.feed(piece):
                        yield json.dumps({"think" if kind == "think" else "t": txt}) + NL
                for kind, txt in split.end():
                    yield json.dumps({"think" if kind == "think" else "t": txt}) + NL
                if info.get("done_reason") == "length":
                    yield json.dumps({"cut": True}) + NL
                yield json.dumps({"done": True}) + NL
            except Exception as e:                               # noqa: BLE001 — the page shows it
                yield json.dumps({"error": str(e)[:300]}) + NL
        return Response(stream_with_context(run()), mimetype="application/x-ndjson",
                        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"})

    return bp
