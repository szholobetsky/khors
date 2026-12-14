![khors](https://raw.githubusercontent.com/szholobetsky/simrgl/main/images/logo/khors.png)

# khors (Хорс)

A markdown document editor drawer for a Flask host (vyrii, alkonost): write md beside the host's page, see it as
it will print, **Save as md / ODT / ODP / HTML** in a theme. Standard library + Flask; LibreOffice is not needed to make
the files (only to open them).

khors is part of the SIMARGL pantheon: it lives inside vyrii and alkonost, beside their chat and their plans,
and writes only the documents a person saves.

Not a server: no port, no password, no network guard of its own — the host mounts the Blueprint and keeps its
own (`concepts/DOCUMENT_EDITOR.md` in the simrgl repo).

## In a host

```python
from khors.web import blueprint
app.register_blueprint(blueprint(root=Path.home() / ".vyrii", writable=lambda p: True))
```

```html
<link rel="stylesheet" href="/khors/static/khors.css">
<script src="/khors/static/khors.js"></script>
<script> Khors.open({ path: "docs/my.md", base: "/khors" }) </script>
```

KaTeX and mermaid come from the host page (vyrii and alkonost load both). `/khors/?path=docs/my.md` is the editor
alone (full window), for a link.

vyrii: Files → a `.md` → **✎ Edit**; Files → **✎ New document**. Documents live in `~/.vyrii`, written under the
same rule as Files (never vyrii's own state).

## Ask the model (✍︎, Ctrl+K)

Select text → the model rewrites it; no selection → the model writes at the cursor. A request in your own words
("describe structuralism — first why it appeared, at the end its main critique"), a model, **▶ Generate** (or Ctrl+Enter). The answer
comes as a **proposal**: streamed as it is written, shown as a word diff "was → becomes", editable; **Accept**
puts it in (Ctrl+Z undoes), **Again**, **Drop**. While a proposal is open the document is read-only, so the
place cannot move.

The model never sees the whole document (`khors/assist.py`): the plan (its headings, the current one marked),
~450 characters before and after the place, the selection, the request — and, when the host gives it, the last
3 chat messages (never written back into the chat). ≈ 2k characters: fits a 4k context. Python joins the piece
(blank lines around a block, a space inside a line); numbers stay the export's.

The host's models: `blueprint(..., chat=fn(messages, model) -> text pieces, models=fn, default_model=fn)`
(vyrii passes its own: the chat's models, backends and host queue). Without them: Ollama on this machine
(`KHORS_OLLAMA` / `OLLAMA_HOST`), the previous model unloaded when the model changes.

**Host** beside the model: empty — the host app's models (its address shown greyed); an Ollama address typed
there (`127.0.0.1:11434`, `http://name:11434`; no path, no other scheme) — that machine's models and calls through
khors's own client, remembered in the browser; **⟳** / Enter reads the models again (as simargl's "Look again").

**Thinking**: ticked, the model is asked to think first. Whatever thinking comes (ticked, or a model that always
thinks) is written greyed into the proposal while the model thinks and replaced by the answer's first words —
nothing of it goes into the document (`<think>` split off by `assist.ThinkSplit`, sent as `{"think"}` events).

**Context / Answer max** (`num_ctx` / `num_predict`): said, not inherited unseen — empty = 4096 (8192 with Thinking)
and no limit of ours; the line under the request shows what went: `→ model @ host · num_ctx · num_predict ·
thinking`. When the model only thought (or Ollama says the answer was cut), the drawer says which to raise.
A host's `chat` gets `think`, `num_ctx`, `num_predict` when its signature takes them.

## Whole page, own tab, nothing overwritten

- **⛶** — the drawer over the whole page; pressed again it is as it was (remembered).
- **↗** — the file in a browser tab of its own: the editor page `/khors/?path=…` of the same host (saved first;
  the drawer closes, so the file is not open twice). Several files = several tabs. A host behind a password
  gives `authKey` — the `sessionStorage` key of its login (vyrii: `vyrii_creds`); the tab gets a copy of it and
  khors sends it itself. The host must let the page `/khors/` itself through (a static page, no data); its data
  routes stay behind the password. Not shown for a host's own item (`save`, alkonost).
- **Nothing overwritten**: a save carries the version of the file the page opened (a hash of its bytes). When the
  file on disk is another now — another tab, another program, a path typed onto an existing file — the server
  answers 409 and writes nothing; AutoSave stops; **Reload from disk** (your changes here are lost, asked first)
  or **Overwrite**. A host that keeps the file itself (`save`) checks nothing here.

## The two panes

A splitter between the text and the preview (drag; double click = halves; remembered); **[ ]** on a pane puts
that pane alone over the whole drawer, pressed again both panes come back; ⇆ side by side / one above the other.

## Element buttons

Under the bar: **H** (a line: `#` → `##` → `###` → text), **B**, *I*, `code`, link; list, numbered list (`1.` on
every line — the export counts), quote (on the lines the selection touches; a second press takes it off);
table, formula (`$…$` around a selection inside a line, else a `$$` block), diagram (mermaid), code block, rule
(on their own lines at the cursor, the placeholder selected). Everything goes through the browser's undo.

## Beside a chat, inside a host's panel

`Khors.open({..., push: true})` — the page makes room (a split screen, half the window at first);
`context: () => [{role, content}, …]` — the chat's messages, the drawer's "with the chat" sends the last 3;
`model: () => id` — the host's current model. `Khors.insert(text)` puts a text (a chat answer) at the cursor
as a block. `save: async text => …` + `title` + `name` — the host keeps the file (no path field; an export
downloads `<name>.odt`).

vyrii: a chat holds any number of documents (`history.db` `chat_docs`: a link to a `.md` under `~/.vyrii`, never
its text in the chat). Chat → **✎ Document** — none yet: a new one in `~/.vyrii/documents/`; else the list of the
chat's documents, **＋ New document**, × takes one off the chat (the file stays). A document is linked when first
saved; Files → a `.md` → **📎 To chat** links any. **→📄** under a message puts it into the open document (else
the chat's last one).

alkonost: the side panel's **☀** (beside the plain editor's ✎, which stays — alkonost is mostly for reading)
opens the plan item / spec in the drawer and saves through alkonost's own routes; models from the Ollama host of
its Settings (`~/.1bcoder/config.yml`) or the Host typed in the drawer. Without khors there is no ☀.

## Markdown

Headings, paragraphs, lists (`-`, `1.`, nested), quotes, pipe tables, code, `$…$` / `$$…$$` formulas (KaTeX),
```` ```mermaid ```` diagrams, `**bold**`, `*italic*`, `~~struck~~`, links.

**Numbers belong to the export, not the text**: ordered lists are numbered by the office program; with
*Number headings* the headings are too (a number typed in a heading is dropped). Insert a section anywhere —
nothing to renumber. A first heading used once at its level is the title.

One parser (`khors/mdparse.py`) makes the preview, the .odt, the .odp and the .html: the drawer shows what the file
gets.

- **Formulas**: the page renders each with KaTeX to MathML — embedded in the .odt / .odp as LibreOffice's own
  formula objects (editable there), in the theme's text colour.
- **Diagrams**: the page renders each with mermaid to SVG, its CSS moved into attributes (LibreOffice reads no
  `<style>`), labels as SVG text.
- **HTML** (*Save as HTML*): one standalone file, the theme as CSS, tables as tables, each formula as MathML
  (every browser draws it itself) and each diagram as its SVG — no scripts, no CDN, opens offline. Scripts,
  HTML inside an SVG and `on…` attributes are taken out of the diagrams.
- From the console (`khors export`) formulas and diagrams stay as text in the .odt / .odp; the .html then
  loads KaTeX and mermaid from the CDN and draws them when opened (needs the internet once).

## Themes

Built in: `strict`, `paper` and the 8 colour schemes of vyrii / alkonost. **Your own**: copy a file from
`khors/themes/` into `~/.khors/themes/` (`$KHORS_HOME/themes`), give it a new name, change the colours — it is in
the list at once (★). A file of your own with a built-in's name replaces it; a file that does not read is listed
under ⓘ with the reason.

```json
{"about": "what it is for", "bg": "#FFFFFF", "surface": "#F4F1EA", "text": "#1A1A1A", "muted": "#555555",
 "accent": "#1F3A5F", "on_accent": "#FFFFFF", "border": "#1F3A5F", "font": "Liberation Serif"}
```

Only `bg`, `text`, `accent` are required.

## Console

```
khors export doc.md --odt --odp --html --theme paper --numbered
khors themes
```

## Tests

`python -m pytest tests` (parser, ODF parts well formed, HTML, themes folder, paths, the Blueprint).

---

## Part of the SIMARGL toolkit

khors is one of fifteen tools that together form an **intellectual development support system**:

| Tool | Role |
|---|---|
| **[simargl](https://github.com/szholobetsky/simargl)** | Task-to-code retrieval — given a task description, finds which files and modules are likely affected, using semantic similarity over git history |
| **[svitovyd](https://github.com/szholobetsky/svitovyd)** | Project map — scans any codebase and produces a structural map of definitions and cross-file dependencies; queried from the CLI, a web UI with a layered map, or an MCP server |
| **[1bcoder](https://github.com/szholobetsky/1bcoder)** | AI coding assistant for small local models — surgical context management, agents, parallel inference, proc scripts |
| **[yasna](https://github.com/szholobetsky/yasna)** | Session memory — indexes conversations from all AI agents so you can find what was discussed, when, and where |
| **[radogast](https://github.com/szholobetsky/radogast)** | Context drift monitor — measures how far an AI agent's conversation has drifted from the original task |
| **[vyrii](https://github.com/szholobetsky/vyrii)** | Local AI web UI — chat, translate, web research, RAG and file management in the browser (Flask); powered by Ollama or any OpenAI-compatible backend |
| **[syryn](https://github.com/szholobetsky/syryn)** | Bluetooth identity beacon for headless devices — the device's IP is its Bluetooth name; hostname, mDNS and network interfaces on request |
| **[alkonost](https://github.com/szholobetsky/alkonost)** | Browser cockpit for 1bcoder's flows — the `deepagent_*` spec pipeline (plan tree → specs → task board) and the glossary (build, browse, search), tuned for small local models |
| **[gamayun](https://github.com/szholobetsky/gamayun)** | Statistical ontology without an LLM — builds triples of terms, identifiers, files and modules from task history or a folder of documents and code; every triple carries its significance test |
| **[mokosh](https://github.com/szholobetsky/mokosh)** | Dataset gathering — commits of a git repository and the tasks of its tracker (Jira, GitHub, GitLab, YouTrack) in one SQLite database that the other tools read |
| **[magura](https://github.com/szholobetsky/magura)** | The image of a term across the code, without a build — glossary term → code names → files; the consensus of simargl, gamayun, svitovyd, the glossary and boyan with each source's singles; a field traced through the layers |
| **[boyan](https://github.com/szholobetsky/boyan)** | The project's own vocabulary — the names a project uses for its parts, learned from its files and task history without an LLM, and a translator (word2vec on the project) from anyone's words to those names and their files; magura's fifth, independent source |
| **[khors](https://github.com/szholobetsky/khors)** | Markdown document editor inside vyrii and alkonost — write beside the chat, a small local model rewrites the selection or writes at the cursor (shown as a diff to accept), Save as md / ODT / ODP in a theme with formulas and diagrams as LibreOffice objects |
| **[chur](https://github.com/szholobetsky/chur)** | Projects as folders of md files — a table of your projects with their fields (sort, filter, saved views), a full-text search that shows the place, the values used in each field, and the same words in the other tools' records (yasna, 1bcoder, alkonost, vyrii); no database, the files are the only truth |
| **[panteon](https://github.com/szholobetsky/panteon)** | The pantheon in one install — `pip install panteon` (Linux: `pipx install --include-deps panteon`) brings every tool; `panteon status` / `update` find every copy on the computer and update each the way it was installed; `panteon doctor` checks Python, PATH, Ollama's models by class and the autostart of vyrii and syryn |

- **simargl** finds the code related to a task by vector search over the task history (embeddings).
- **svitovyd** answers: *how is the code structured and what depends on what?*
- **1bcoder** answers: *how do I work with local models efficiently?*
- **yasna** answers: *where did I already discuss this?*
- **radogast** answers: *is the AI agent still on track toward the goal?*
- **vyrii** answers: *how do I access all of this through a browser?*
- **syryn** answers: *what is the address of this headless device?*
- **alkonost** answers: *how do I turn one task description into a reviewed, working plan — and see the project's glossary — without a big model or a big context window?*
- **gamayun** finds the code related to a task through an ontology of significant links between words, files and modules (no LLM).
- **mokosh** prepares the initial dataset from version control and the issue tracker.
- **magura** answers: *where does this business term live in the code, and which files do all the tools point to?*
- **boyan** answers: *what does this project call the thing I am describing, and where does it live?*
- **khors** answers: *how do I turn a chat, a plan or my notes into a document I can hand over — a text or slides — with a small model's help?*
- **chur** answers: *what am I working on, what did I decide in each project, and where did I write it down?*
- **panteon** answers: *how do I install, update and check all of this in one go?*

Together they cover the full development loop: gather the history, understand the codebase, find relevant history, work with AI locally, remember what was decided, and verify the context stays on target.

The name comes from Slavic mythology. Khors (Хорс) is the god of the sun's disk, one of the gods whose idols Prince Volodymyr set on the hill of Kyiv. A fitting name for a tool that brings a text into the light: what you write is seen as it will be printed — and in alkonost it opens with the ☀ button.

---

## License

MIT. See [LICENSE](LICENSE).

## About

(c) 2026 Stanislav Zholobetskyi, Oleh Andriichuk  
Institute for Information Recording, National Academy of Sciences of Ukraine, Kyiv  
PhD research: «Intelligent Technology for Software Development and Maintenance Support»
