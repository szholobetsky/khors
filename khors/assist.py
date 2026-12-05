"""khors — the model writes one piece of the document; Python does the rest (concepts/DOCUMENT_EDITOR.md §3a).

The model never sees the whole document. A call holds (≈ 0.5–1.5k tokens, fits a 4k context and gpt-oss's
thinking): the plan of the document (its headings, the one we are under marked), the sentences just before and
after the place, the selected text (when there is one), the request, and — when the host gives it — a few last
messages of the chat. Two forms, both tried in an idea test (simrgl DOCUMENT_EDITOR.md, R2) as the ones small models can do:

  selection -> "rewrite": the model writes the new text for the selection, whole (W)
  cursor    -> "insert":  the model writes the text that goes between "before" and "after"

The answer is a proposal: the person sees it, may edit it, accepts or drops it. Numbers are never the model's
business (the export numbers headings and lists).

context(text, start, end, request, chat) -> {"mode", "messages", "chars", "where"}
clean(answer) -> the text to put in (a fence around the whole answer, a "Here is…" line, <think> removed)
"""
import json
import os
import re
import urllib.error
import urllib.request

from .mdparse import blocks

MAX_SELECTION = 6000          # characters; more -> ask for a smaller selection (a 4k context)
AROUND = 450                  # characters of text before / after the place
OUTLINE_CHARS = 1400
CHAT_CHARS = 1500
CHAT_LAST = 3

SENT_END = re.compile(r"(?<=[.!?…:;])\s+|\n\s*\n")


def _tail(s, n):
    """The last ~n characters of s, cut at a sentence or line start."""
    if len(s) <= n:
        return s
    cut = s[-n:]
    m = SENT_END.search(cut)
    return cut[m.end():] if m and m.end() < len(cut) - 20 else cut


def _head(s, n):
    if len(s) <= n:
        return s
    cut = s[:n]
    ends = list(SENT_END.finditer(cut))
    return cut[:ends[-1].start() + 1] if ends and ends[-1].start() > 20 else cut


def outline(text, pos):
    """The document's headings, one per line, indented by level; the section holding `pos` marked."""
    line_no = text.count("\n", 0, pos)
    at_line_start = pos == 0 or text[pos - 1] == "\n"
    heads = [b for b in blocks(text) if b["k"] == "h"]
    here = None
    for i, h in enumerate(heads):
        # the cursor at the start of a heading's line is before that heading: the end of the section above
        if h["line"] < line_no or (h["line"] == line_no and not at_line_start):
            here = i
    lines = []
    for i, h in enumerate(heads):
        t = h["text"] if len(h["text"]) <= 80 else h["text"][:77] + "…"
        lines.append("  " * (h["level"] - 1) + t + ("    <-- HERE" if i == here else ""))
    if here is None and heads:
        lines.insert(0, "(HERE: before the first heading)")
    out = "\n".join(lines)
    if len(out) > OUTLINE_CHARS:                     # a long plan: keep the part around HERE
        k = here or 0
        lo, hi = max(0, k - 12), min(len(lines), k + 12)
        out = "\n".join((["…"] if lo else []) + lines[lo:hi] + (["…"] if hi < len(lines) else []))
    return out, (heads[here]["text"] if here is not None else "")


def _chat_text(chat):
    if not chat:
        return ""
    out, total = [], 0
    for m in chat[-CHAT_LAST:]:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            continue
        c = str(m.get("content") or "").strip()
        c = re.sub(r"<think>.*?</think>", "", c, flags=re.S).strip()
        if len(c) > 600:
            c = c[:600] + " …"
        out.append(f"{m['role']}: {c}")
        total += len(c)
        if total > CHAT_CHARS:
            break
    return "\n".join(out)


SYSTEM = ("You help write a document in markdown. You write only the text asked for — no explanations, no "
          "notes, no quotes around it. Write in the language of the document unless the request says otherwise. "
          "Do not number headings or list items by hand where the document does not.")


def context(text, start, end, request, chat=None):
    start, end = max(0, min(start, len(text))), max(0, min(end, len(text)))
    if end < start:
        start, end = end, start
    sel = text[start:end]
    if len(sel) > MAX_SELECTION:
        raise ValueError(f"the selection is {len(sel)} characters; select at most {MAX_SELECTION}")
    request = (request or "").strip()
    if not request:
        raise ValueError("write what to do")
    before, after = _tail(text[:start], AROUND), _head(text[end:], AROUND)
    plan, section = outline(text, start)
    parts = []
    if plan:
        parts.append(f"The plan of the document (its headings):\n{plan}")
    chat_part = _chat_text(chat)
    if chat_part:
        parts.append(f"From the conversation beside the document (for background):\n{chat_part}")
    if sel.strip():
        mode = "rewrite"
        parts.append(f"Text just before the selection:\n<<<\n{before.strip() or '(the start of the document)'}\n>>>")
        parts.append(f"THE SELECTED TEXT:\n<<<\n{sel}\n>>>")
        parts.append(f"Text just after the selection:\n<<<\n{after.strip() or '(the end of the document)'}\n>>>")
        parts.append(f"Request: {request}\n\nWrite only the new text that replaces THE SELECTED TEXT, whole, in "
                     "markdown. Keep what the request does not ask to change.")
    else:
        mode = "insert"
        parts.append(f"Text before the place:\n<<<\n{before.strip() or '(the start of the document)'}\n>>>")
        parts.append(f"Text after the place:\n<<<\n{after.strip() or '(the end of the document)'}\n>>>")
        parts.append(f"Request: {request}\n\nWrite only the new text that goes at the place between them, in "
                     "markdown. Do not repeat the text before or after.")
    user = "\n\n".join(parts)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    return {"mode": mode, "messages": messages, "chars": len(SYSTEM) + len(user),
            "where": section, "selection": len(sel)}


CHATTER = re.compile(r"^(here(?:'s| is)[^\n]*:|sure[^\n]*[:.!]|certainly[^\n]*[:.!]|ось[^\n]*:|звісно[^\n]*[:.!])\s*\n",
                     re.I)


def clean(answer):
    a = re.sub(r"<think>.*?</think>", "", answer or "", flags=re.S).strip("\n")
    a = CHATTER.sub("", a.lstrip(), count=1)
    m = re.match(r"^\s*```[\w-]*\s*\n(.*)\n\s*```\s*$", a, re.S)       # one fence around the whole answer
    if m and "```" not in m.group(1):
        a = m.group(1)
    a = re.sub(r"^<<<\s*\n|\n\s*>>>\s*$", "", a.strip("\n"))
    return a.strip("\n")


# ── the default model: Ollama on this machine (a host passes its own `chat` / `models`) ──

def ollama_host():
    return (os.environ.get("KHORS_OLLAMA") or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")


def _url(h):
    return h if h.startswith("http") else "http://" + h


def ollama_models(host=None):
    with urllib.request.urlopen(_url(host or ollama_host()) + "/api/tags", timeout=10) as r:
        return [m["name"] for m in json.load(r).get("models", [])]


_LAST = {"model": None}


def _unload(model, host=None):
    """Ollama keeps a model loaded 5 min after its last call: switching models in the drawer would pile them up
    in memory (simrgl DOCUMENT_EDITOR.md, R2) — the previous one is unloaded when the model changes."""
    req = urllib.request.Request(_url(host or ollama_host()) + "/api/generate",
                                 json.dumps({"model": model, "keep_alive": 0}).encode(),
                                 {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=30).read()
    except Exception:                                            # noqa: BLE001 — best effort
        pass


def ollama_chat(messages, model, num_ctx=4096, host=None, think=False, num_predict=None, info=None):
    """Stream the answer's text. think: ask the model to think (the drawer's "Thinking"); else thinking is
    turned off where the model allows it. Whatever thinking comes (a model that always thinks) is streamed too,
    as <think>…</think> — the same form as vyrii's stream_chat, so the drawer shows it as the chat does.
    host: an Ollama address (a host app's own setting, e.g. alkonost's), else ollama_host().
    num_predict: the answer's limit in tokens (None: the model's own). info: a dict that gets Ollama's
    done_reason ("length" = cut by num_ctx / num_predict)."""
    if _LAST["model"] and _LAST["model"] != model:
        _unload(_LAST["model"], host)
    _LAST["model"] = model
    body = {"model": model, "messages": messages, "stream": True, "think": bool(think),
            "options": {"temperature": 0.3, "num_ctx": num_ctx}}
    if num_predict:
        body["options"]["num_predict"] = num_predict
    for attempt in (0, 1):
        req = urllib.request.Request(_url(host or ollama_host()) + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        try:
            in_think = False
            with urllib.request.urlopen(req, timeout=1800) as r:
                for line in r:
                    if not line.strip():
                        continue
                    d = json.loads(line)
                    if d.get("error"):
                        raise RuntimeError(d["error"])
                    msg = d.get("message") or {}
                    if msg.get("thinking"):
                        if not in_think:
                            yield "<think>"
                            in_think = True
                        yield msg["thinking"]
                    piece = msg.get("content") or ""
                    if piece:
                        if in_think:
                            yield "</think>"
                            in_think = False
                        yield piece
                    if d.get("done"):
                        if info is not None:
                            info["done_reason"] = d.get("done_reason")
                        break
            if in_think:
                yield "</think>"
            return
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            if attempt == 0 and "think" in msg:
                body.pop("think")
                continue
            raise RuntimeError(msg[:300]) from None


class ThinkSplit:
    """Splits a stream of text pieces into ("think", text) / ("text", text) by <think>…</think> — the tags may
    come as pieces of their own (vyrii's stream_chat, ollama_chat above) or inside the model's text (a model
    that writes them itself), even cut between two pieces."""

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self):
        self.buf, self.inside = "", False

    def feed(self, piece):
        self.buf += piece
        out = []
        while True:
            tag = self.CLOSE if self.inside else self.OPEN
            i = self.buf.find(tag)
            if i >= 0:
                if i:
                    out.append(("think" if self.inside else "text", self.buf[:i]))
                self.buf, self.inside = self.buf[i + len(tag):], not self.inside
                continue
            keep = 0                                           # a tag's beginning at the end waits for the rest
            for k in range(min(len(tag) - 1, len(self.buf)), 0, -1):
                if tag.startswith(self.buf[-k:]):
                    keep = k
                    break
            if len(self.buf) > keep:
                out.append(("think" if self.inside else "text", self.buf[:len(self.buf) - keep]))
                self.buf = self.buf[len(self.buf) - keep:]
            return out

    def end(self):
        rest, self.buf = self.buf, ""
        return [("think" if self.inside else "text", rest)] if rest else []
