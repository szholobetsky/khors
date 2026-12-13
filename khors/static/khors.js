/* khors — the md editor drawer. One file, no build step, no library of its own: KaTeX and mermaid are the host
   page's (vyrii and alkonost load both); without them the preview shows the TeX / the diagram source and the
   export keeps them as text.

   Khors.open({path, text, base, lang, full, onSaved})   path: a .md under the host's documents folder (relative);
                                                text: start with this text instead of reading the file;
                                                base: the Blueprint's prefix (default "/khors");
                                                full: fill the window (the editor page), no resize handle;
                                                onSaved(path): called after a save or an export (a host's Files refresh);
                                                model: the model to start with;
                                                context(): the host's chat as [{role, content}] — then "with the chat"
                                                appears and its last messages go to the model as background.
   Khors.setLang(lang) — the host's language changed: the open drawer's texts and tooltips follow (en uk de fr es pt)
   Khors.text() — the editor's text now (unsaved included)
   Khors.close()   Khors.isOpen()   Khors.path()   Khors.insert(text) — a chat answer into the document at the cursor
   more opts: onChange() — the text changed (typed, an element, an accepted proposal); push (the page makes room: a split screen), save(text) + title + name (the host keeps the file:
              no path field; an export downloads <name>.odt), onClose().
              authKey: the sessionStorage key where the host keeps its Basic login (vyrii: "vyrii_creds") — khors
              sends it itself, so ↗ (the file in a tab of its own) reaches a host behind a password.
   Saving carries the version of the file opened: a file changed on disk meanwhile (another tab, another program)
   is not overwritten (409) — Reload / Overwrite; ⛶ the drawer over the whole page; ↗ the file in a tab of its own.

   The preview comes from the server (/preview): the same parser as the .odt / .odp, so the page shows what the
   file gets. Before an export the page draws what the server lists (/scan): each formula as MathML with its size,
   each diagram as SVG (labels as SVG text, not HTML — LibreOffice reads no HTML inside an SVG). */
(function () {
  "use strict";

  const L = {
    en: {
      path: "File", save: "Save", saved: "Saved", saving: "Saving…", unsaved: "Not saved", theme: "Theme",
      autosave: "AutoSave", autosave_title: "Save every change by itself (a second after you stop typing)",
      numbered: "Number headings", odt: "Save as ODT", odp: "Save as ODP", html: "Save as HTML", exporting: "Making {f}…",
      exported: "Saved {p}", download: "download", close: "Close", layout: "Side by side / one under the other",
      own_themes: "Your own themes: copy a theme's .json into {d}, change its colours — it appears in this list.",
      bad_theme: "Not read: {f} — {e}", need_path: "Give the file a name first (e.g. docs/my.md)",
      error: "Error: {e}", discard: "The text is not saved. Close anyway?", new_doc: "New document",
      wide: "Over the whole page / back", newtab: "Open in a browser tab of its own (saved first, the drawer closes)", reload: "Reload from disk", overwrite: "Overwrite", reload_confirm: "Your changes here will be lost. Reload the file from disk?", reloaded: "Reloaded from disk", conflict_changed: "Not saved: the file changed on disk since it was opened here (another tab or program)", conflict_exists: "Not saved: {p} already exists", conflict_gone: "Not saved: the file was deleted or moved since it was opened",
      no_katex: "formulas stay as TeX (no KaTeX on this page)", no_mermaid: "diagrams stay as code (no mermaid on this page)",
      ask: "✍︎ Ask the model", ask_title: "Ask the model to write here (Ctrl+K): a selection is rewritten, at the cursor text is inserted",
      where_sel: "Rewrite the selection ({n} characters)", where_cur: "Insert at the cursor (line {n})", in_section: "section: {s}",
      req_ph: "What to write or change, e.g.: describe structuralism — first why it appeared, at the end its main critique",
      host: "Host", host_title: "An Ollama address (127.0.0.1:11434, http://name:11434). Empty: the models of this page",
      reload_title: "Read the models again", host_default: "this page's models", loading_models: "Reading the models…",
      models_found: "{n} models · {h}",
      think: "Thinking", think_title: "Ask the model to think first; its thinking is shown in the proposal until the answer begins",
      thinking_now: "The model thinks… {n} characters", thought: "thought {n} characters",
      max_title: "This pane over the whole drawer; again: both panes", split_title: "Drag to resize; double click: halves",
      ctx: "Context", ctx_title: "num_ctx: the tokens the model holds — the prompt (~2k characters ≈ 600 tokens), its thinking and the answer. Empty: 4096, with Thinking 8192",
      predict: "Answer max", predict_title: "num_predict: the most tokens the model writes (thinking included). Empty: no limit of ours",
      no_limit: "no limit", on: "on", off: "off",
      sent: "→ {m} @ {h} · num_ctx {c} · num_predict {p} · thinking {k}",
      only_thought: "The model only thought and did not get to the answer: raise Context (or Answer max), or untick Thinking",
      cut: "The answer stopped at a limit: raise Context or Answer max",
      model: "Model", with_chat: "with the chat", generate: "▶ Generate", stop: "Stop", writing: "The model writes…",
      prompt_size: "the model sees {n} characters", proposal: "Proposal (you can edit it)", was: "Was → becomes",
      accept: "Accept", again: "Again", drop: "Drop", no_models: "No models: {e}", empty_answer: "The model wrote nothing",
      accepted: "Put into the document (Ctrl+Z undoes)",
      el_h: "Heading: # → ## → ### → text", el_b: "Bold", el_i: "Italic", el_code: "Code in a line", el_link: "Link",
      el_ul: "List", el_ol: "Numbered list (the export counts)", el_quote: "Quote", el_table: "Table",
      el_math: "Formula (KaTeX): $…$ around a selection in a line, else a $$ block", el_diagram: "Diagram (mermaid)",
      el_fence: "Code block", el_hr: "Rule", ph_text: "text", ph_link: "link text", ph_col: "Column", ph_step: "Step",
    },
    uk: {
      path: "Файл", save: "Зберегти", saved: "Збережено", saving: "Зберігаю…", unsaved: "Не збережено", theme: "Тема",
      autosave: "Автозбереження", autosave_title: "Зберігати кожну зміну саму (за секунду після того, як ви перестали друкувати)",
      numbered: "Нумерувати заголовки", odt: "Зберегти як ODT", odp: "Зберегти як ODP", html: "Зберегти як HTML", exporting: "Роблю {f}…",
      exported: "Збережено {p}", download: "завантажити", close: "Закрити", layout: "Поруч / одне під одним",
      own_themes: "Власні теми: скопіюйте .json теми в {d}, змініть кольори — тема з'явиться в цьому списку.",
      bad_theme: "Не прочитано: {f} — {e}", need_path: "Спершу дайте файлу ім'я (напр. docs/my.md)",
      error: "Помилка: {e}", discard: "Текст не збережено. Все одно закрити?", new_doc: "Новий документ",
      wide: "На всю сторінку / назад", newtab: "Відкрити в окремій вкладці браузера (спершу збереже, шухляда закриється)", reload: "Перечитати з диска", overwrite: "Перезаписати", reload_confirm: "Зміни тут буде втрачено. Перечитати файл з диска?", reloaded: "Перечитано з диска", conflict_changed: "Не збережено: файл на диску змінився, відколи його тут відкрили (інша вкладка чи програма)", conflict_exists: "Не збережено: {p} уже існує", conflict_gone: "Не збережено: файл видалили чи перемістили, відколи його відкрили",
      no_katex: "формули лишаться TeX (на сторінці нема KaTeX)", no_mermaid: "діаграми лишаться кодом (на сторінці нема mermaid)",
      ask: "✍︎ Попросити модель", ask_title: "Попросити модель написати тут (Ctrl+K): виділене переписується, у місце курсора вставляється",
      where_sel: "Переписати виділене ({n} знаків)", where_cur: "Вставити в місце курсора (рядок {n})", in_section: "розділ: {s}",
      req_ph: "Що написати чи змінити, напр.: опиши що таке структуралізм — на початку причини виникнення, в кінці головну критику",
      host: "Хост", host_title: "Адреса Ollama (127.0.0.1:11434, http://name:11434). Порожньо: моделі цієї сторінки",
      reload_title: "Перечитати моделі", host_default: "моделі цієї сторінки", loading_models: "Читаю моделі…",
      models_found: "{n} моделей · {h}",
      think: "Думати", think_title: "Попросити модель спершу подумати; її думки видно в пропозиції, доки не почнеться відповідь",
      thinking_now: "Модель думає… {n} знаків", thought: "думала {n} знаків",
      max_title: "Ця панель на всю шухляду; ще раз: обидві панелі", split_title: "Тягніть, щоб змінити розмір; подвійний клік: навпіл",
      ctx: "Контекст", ctx_title: "num_ctx: скільки токенів тримає модель — запит (~2 тис. знаків ≈ 600 токенів), її думки й відповідь. Порожньо: 4096, з «Думати» 8192",
      predict: "Макс. відповідь", predict_title: "num_predict: найбільше токенів, які модель напише (разом із думками). Порожньо: без нашого обмеження",
      no_limit: "без обмеження", on: "так", off: "ні",
      sent: "→ {m} @ {h} · num_ctx {c} · num_predict {p} · думати {k}",
      only_thought: "Модель лише думала й не дійшла до відповіді: збільште Контекст (або Макс. відповідь) чи зніміть «Думати»",
      cut: "Відповідь обірвалася на обмеженні: збільште Контекст або Макс. відповідь",
      model: "Модель", with_chat: "з чатом", generate: "▶ Генерувати", stop: "Зупинити", writing: "Модель пише…",
      prompt_size: "модель бачить {n} знаків", proposal: "Пропозиція (можна правити)", was: "Було → стане",
      accept: "Прийняти", again: "Ще раз", drop: "Відкинути", no_models: "Немає моделей: {e}", empty_answer: "Модель нічого не написала",
      accepted: "Вставлено в документ (Ctrl+Z скасовує)",
      el_h: "Заголовок: # → ## → ### → текст", el_b: "Жирний", el_i: "Курсив", el_code: "Код у рядку", el_link: "Посилання",
      el_ul: "Список", el_ol: "Нумерований список (рахує експорт)", el_quote: "Цитата", el_table: "Таблиця",
      el_math: "Формула (KaTeX): $…$ навколо виділеного в рядку, інакше блок $$", el_diagram: "Діаграма (mermaid)",
      el_fence: "Блок коду", el_hr: "Лінія", ph_text: "текст", ph_link: "текст посилання", ph_col: "Колонка", ph_step: "Крок",
    },
    de: {
      path: "Datei", save: "Speichern", saved: "Gespeichert", saving: "Speichere…", unsaved: "Nicht gespeichert", theme: "Thema",
      autosave: "Automatisch speichern", autosave_title: "Jede Änderung von selbst speichern (eine Sekunde nach dem letzten Tastendruck)",
      numbered: "Überschriften nummerieren", odt: "Als ODT speichern", odp: "Als ODP speichern", html: "Als HTML speichern", exporting: "Erstelle {f}…",
      exported: "Gespeichert: {p}", download: "herunterladen", close: "Schließen", layout: "Nebeneinander / untereinander",
      own_themes: "Eigene Themen: kopieren Sie die .json eines Themas nach {d}, ändern Sie die Farben — es erscheint in dieser Liste.",
      bad_theme: "Nicht gelesen: {f} — {e}", need_path: "Geben Sie der Datei zuerst einen Namen (z. B. docs/my.md)",
      error: "Fehler: {e}", discard: "Der Text ist nicht gespeichert. Trotzdem schließen?", new_doc: "Neues Dokument",
      wide: "Über die ganze Seite / zurück", newtab: "In einem eigenen Browser-Tab öffnen (erst speichern, die Schublade schließt sich)", reload: "Von der Festplatte neu laden", overwrite: "Überschreiben", reload_confirm: "Ihre Änderungen hier gehen verloren. Datei neu laden?", reloaded: "Neu geladen", conflict_changed: "Nicht gespeichert: die Datei wurde geändert, seit sie hier geöffnet wurde (anderer Tab oder anderes Programm)", conflict_exists: "Nicht gespeichert: {p} existiert bereits", conflict_gone: "Nicht gespeichert: die Datei wurde gelöscht oder verschoben",
      no_katex: "Formeln bleiben TeX (kein KaTeX auf dieser Seite)", no_mermaid: "Diagramme bleiben Code (kein mermaid auf dieser Seite)",
      ask: "✍︎ Das Modell fragen", ask_title: "Das Modell hier schreiben lassen (Strg+K): eine Auswahl wird umgeschrieben, am Cursor wird Text eingefügt",
      where_sel: "Auswahl umschreiben ({n} Zeichen)", where_cur: "Am Cursor einfügen (Zeile {n})", in_section: "Abschnitt: {s}",
      req_ph: "Was geschrieben oder geändert werden soll, z. B.: beschreibe den Strukturalismus — zuerst warum er entstand, am Ende seine Hauptkritik",
      host: "Host", host_title: "Eine Ollama-Adresse (127.0.0.1:11434, http://name:11434). Leer: die Modelle dieser Seite",
      reload_title: "Modelle neu lesen", host_default: "Modelle dieser Seite", loading_models: "Lese die Modelle…",
      models_found: "{n} Modelle · {h}",
      think: "Nachdenken", think_title: "Das Modell zuerst nachdenken lassen; sein Denken steht im Vorschlag, bis die Antwort beginnt",
      thinking_now: "Das Modell denkt… {n} Zeichen", thought: "dachte {n} Zeichen",
      max_title: "Dieser Bereich über die ganze Schublade; noch einmal: beide Bereiche", split_title: "Ziehen zum Ändern der Größe; Doppelklick: Hälften",
      ctx: "Kontext", ctx_title: "num_ctx: die Tokens, die das Modell hält — die Anfrage (~2k Zeichen ≈ 600 Tokens), sein Denken und die Antwort. Leer: 4096, mit Nachdenken 8192",
      predict: "Antwort max", predict_title: "num_predict: die meisten Tokens, die das Modell schreibt (Denken inbegriffen). Leer: keine Grenze von uns",
      no_limit: "keine Grenze", on: "an", off: "aus",
      sent: "→ {m} @ {h} · num_ctx {c} · num_predict {p} · Nachdenken {k}",
      only_thought: "Das Modell hat nur nachgedacht und die Antwort nicht erreicht: Kontext (oder Antwort max) erhöhen oder Nachdenken abwählen",
      cut: "Die Antwort endete an einer Grenze: Kontext oder Antwort max erhöhen",
      model: "Modell", with_chat: "mit dem Chat", generate: "▶ Erzeugen", stop: "Stopp", writing: "Das Modell schreibt…",
      prompt_size: "das Modell sieht {n} Zeichen", proposal: "Vorschlag (bearbeitbar)", was: "War → wird",
      accept: "Übernehmen", again: "Noch einmal", drop: "Verwerfen", no_models: "Keine Modelle: {e}", empty_answer: "Das Modell hat nichts geschrieben",
      accepted: "In das Dokument eingefügt (Strg+Z macht es rückgängig)",
      el_h: "Überschrift: # → ## → ### → Text", el_b: "Fett", el_i: "Kursiv", el_code: "Code in der Zeile", el_link: "Link",
      el_ul: "Liste", el_ol: "Nummerierte Liste (der Export zählt)", el_quote: "Zitat", el_table: "Tabelle",
      el_math: "Formel (KaTeX): $…$ um eine Auswahl in einer Zeile, sonst ein $$-Block", el_diagram: "Diagramm (mermaid)",
      el_fence: "Codeblock", el_hr: "Linie", ph_text: "Text", ph_link: "Linktext", ph_col: "Spalte", ph_step: "Schritt",
    },
    fr: {
      path: "Fichier", save: "Enregistrer", saved: "Enregistré", saving: "Enregistrement…", unsaved: "Non enregistré", theme: "Thème",
      autosave: "Enregistrement auto", autosave_title: "Enregistrer chaque modification d'elle-même (une seconde après la dernière frappe)",
      numbered: "Numéroter les titres", odt: "Enregistrer en ODT", odp: "Enregistrer en ODP", html: "Enregistrer en HTML", exporting: "Création de {f}…",
      exported: "Enregistré : {p}", download: "télécharger", close: "Fermer", layout: "Côte à côte / l'un sous l'autre",
      own_themes: "Vos propres thèmes : copiez le .json d'un thème dans {d}, changez ses couleurs — il apparaît dans cette liste.",
      bad_theme: "Non lu : {f} — {e}", need_path: "Donnez d'abord un nom au fichier (p. ex. docs/my.md)",
      error: "Erreur : {e}", discard: "Le texte n'est pas enregistré. Fermer quand même ?", new_doc: "Nouveau document",
      wide: "Sur toute la page / retour", newtab: "Ouvrir dans un onglet à part (enregistré d'abord, le tiroir se ferme)", reload: "Recharger depuis le disque", overwrite: "Écraser", reload_confirm: "Vos modifications ici seront perdues. Recharger le fichier ?", reloaded: "Rechargé depuis le disque", conflict_changed: "Non enregistré : le fichier a changé sur le disque depuis son ouverture ici (autre onglet ou programme)", conflict_exists: "Non enregistré : {p} existe déjà", conflict_gone: "Non enregistré : le fichier a été supprimé ou déplacé",
      no_katex: "les formules restent en TeX (pas de KaTeX sur cette page)", no_mermaid: "les diagrammes restent en code (pas de mermaid sur cette page)",
      ask: "✍︎ Demander au modèle", ask_title: "Demander au modèle d'écrire ici (Ctrl+K) : une sélection est réécrite, au curseur du texte est inséré",
      where_sel: "Réécrire la sélection ({n} caractères)", where_cur: "Insérer au curseur (ligne {n})", in_section: "section : {s}",
      req_ph: "Quoi écrire ou changer, p. ex. : décris le structuralisme — d'abord pourquoi il est apparu, à la fin sa critique principale",
      host: "Hôte", host_title: "Une adresse Ollama (127.0.0.1:11434, http://name:11434). Vide : les modèles de cette page",
      reload_title: "Relire les modèles", host_default: "modèles de cette page", loading_models: "Lecture des modèles…",
      models_found: "{n} modèles · {h}",
      think: "Réfléchir", think_title: "Demander au modèle de réfléchir d'abord ; sa réflexion s'affiche dans la proposition jusqu'au début de la réponse",
      thinking_now: "Le modèle réfléchit… {n} caractères", thought: "a réfléchi {n} caractères",
      max_title: "Ce panneau sur tout le tiroir ; encore : les deux panneaux", split_title: "Faites glisser pour redimensionner ; double clic : moitiés",
      ctx: "Contexte", ctx_title: "num_ctx : les jetons que le modèle garde — la requête (~2k caractères ≈ 600 jetons), sa réflexion et la réponse. Vide : 4096, avec Réfléchir 8192",
      predict: "Réponse max", predict_title: "num_predict : le plus de jetons que le modèle écrit (réflexion comprise). Vide : pas de limite de notre part",
      no_limit: "sans limite", on: "oui", off: "non",
      sent: "→ {m} @ {h} · num_ctx {c} · num_predict {p} · réfléchir {k}",
      only_thought: "Le modèle a seulement réfléchi sans arriver à la réponse : augmentez Contexte (ou Réponse max), ou décochez Réfléchir",
      cut: "La réponse s'est arrêtée à une limite : augmentez Contexte ou Réponse max",
      model: "Modèle", with_chat: "avec le chat", generate: "▶ Générer", stop: "Arrêter", writing: "Le modèle écrit…",
      prompt_size: "le modèle voit {n} caractères", proposal: "Proposition (modifiable)", was: "Avant → après",
      accept: "Accepter", again: "Encore", drop: "Abandonner", no_models: "Aucun modèle : {e}", empty_answer: "Le modèle n'a rien écrit",
      accepted: "Inséré dans le document (Ctrl+Z annule)",
      el_h: "Titre : # → ## → ### → texte", el_b: "Gras", el_i: "Italique", el_code: "Code dans la ligne", el_link: "Lien",
      el_ul: "Liste", el_ol: "Liste numérotée (l'export compte)", el_quote: "Citation", el_table: "Tableau",
      el_math: "Formule (KaTeX) : $…$ autour d'une sélection dans une ligne, sinon un bloc $$", el_diagram: "Diagramme (mermaid)",
      el_fence: "Bloc de code", el_hr: "Ligne", ph_text: "texte", ph_link: "texte du lien", ph_col: "Colonne", ph_step: "Étape",
    },
    es: {
      path: "Archivo", save: "Guardar", saved: "Guardado", saving: "Guardando…", unsaved: "Sin guardar", theme: "Tema",
      autosave: "Autoguardado", autosave_title: "Guardar cada cambio por sí solo (un segundo después de dejar de escribir)",
      numbered: "Numerar los títulos", odt: "Guardar como ODT", odp: "Guardar como ODP", html: "Guardar como HTML", exporting: "Creando {f}…",
      exported: "Guardado: {p}", download: "descargar", close: "Cerrar", layout: "Lado a lado / uno debajo del otro",
      own_themes: "Sus propios temas: copie el .json de un tema en {d}, cambie sus colores — aparece en esta lista.",
      bad_theme: "No leído: {f} — {e}", need_path: "Primero dé un nombre al archivo (p. ej. docs/my.md)",
      error: "Error: {e}", discard: "El texto no está guardado. ¿Cerrar de todos modos?", new_doc: "Documento nuevo",
      wide: "A toda la página / volver", newtab: "Abrir en una pestaña propia (se guarda antes, el cajón se cierra)", reload: "Recargar del disco", overwrite: "Sobrescribir", reload_confirm: "Se perderán los cambios de aquí. ¿Recargar el archivo?", reloaded: "Recargado del disco", conflict_changed: "Sin guardar: el archivo cambió en el disco desde que se abrió aquí (otra pestaña u otro programa)", conflict_exists: "Sin guardar: {p} ya existe", conflict_gone: "Sin guardar: el archivo se borró o se movió",
      no_katex: "las fórmulas quedan en TeX (no hay KaTeX en esta página)", no_mermaid: "los diagramas quedan como código (no hay mermaid en esta página)",
      ask: "✍︎ Pedir al modelo", ask_title: "Pedir al modelo que escriba aquí (Ctrl+K): una selección se reescribe, en el cursor se inserta texto",
      where_sel: "Reescribir la selección ({n} caracteres)", where_cur: "Insertar en el cursor (línea {n})", in_section: "sección: {s}",
      req_ph: "Qué escribir o cambiar, p. ej.: describe el estructuralismo — primero por qué apareció, al final su crítica principal",
      host: "Host", host_title: "Una dirección de Ollama (127.0.0.1:11434, http://name:11434). Vacío: los modelos de esta página",
      reload_title: "Leer los modelos de nuevo", host_default: "modelos de esta página", loading_models: "Leyendo los modelos…",
      models_found: "{n} modelos · {h}",
      think: "Pensar", think_title: "Pedir al modelo que piense primero; su pensamiento se ve en la propuesta hasta que empieza la respuesta",
      thinking_now: "El modelo piensa… {n} caracteres", thought: "pensó {n} caracteres",
      max_title: "Este panel en todo el cajón; otra vez: ambos paneles", split_title: "Arrastre para cambiar el tamaño; doble clic: mitades",
      ctx: "Contexto", ctx_title: "num_ctx: los tokens que el modelo retiene — la petición (~2k caracteres ≈ 600 tokens), su pensamiento y la respuesta. Vacío: 4096, con Pensar 8192",
      predict: "Respuesta máx.", predict_title: "num_predict: el máximo de tokens que el modelo escribe (pensamiento incluido). Vacío: sin límite nuestro",
      no_limit: "sin límite", on: "sí", off: "no",
      sent: "→ {m} @ {h} · num_ctx {c} · num_predict {p} · pensar {k}",
      only_thought: "El modelo solo pensó y no llegó a la respuesta: aumente Contexto (o Respuesta máx.), o desmarque Pensar",
      cut: "La respuesta se detuvo en un límite: aumente Contexto o Respuesta máx.",
      model: "Modelo", with_chat: "con el chat", generate: "▶ Generar", stop: "Detener", writing: "El modelo escribe…",
      prompt_size: "el modelo ve {n} caracteres", proposal: "Propuesta (puede editarla)", was: "Era → será",
      accept: "Aceptar", again: "Otra vez", drop: "Descartar", no_models: "No hay modelos: {e}", empty_answer: "El modelo no escribió nada",
      accepted: "Insertado en el documento (Ctrl+Z deshace)",
      el_h: "Título: # → ## → ### → texto", el_b: "Negrita", el_i: "Cursiva", el_code: "Código en la línea", el_link: "Enlace",
      el_ul: "Lista", el_ol: "Lista numerada (la exportación cuenta)", el_quote: "Cita", el_table: "Tabla",
      el_math: "Fórmula (KaTeX): $…$ alrededor de una selección en una línea, si no un bloque $$", el_diagram: "Diagrama (mermaid)",
      el_fence: "Bloque de código", el_hr: "Línea", ph_text: "texto", ph_link: "texto del enlace", ph_col: "Columna", ph_step: "Paso",
    },
    pt: {
      path: "Arquivo", save: "Salvar", saved: "Salvo", saving: "Salvando…", unsaved: "Não salvo", theme: "Tema",
      autosave: "Salvamento automático", autosave_title: "Salvar cada mudança sozinho (um segundo depois de parar de digitar)",
      numbered: "Numerar os títulos", odt: "Salvar como ODT", odp: "Salvar como ODP", html: "Salvar como HTML", exporting: "Criando {f}…",
      exported: "Salvo: {p}", download: "baixar", close: "Fechar", layout: "Lado a lado / um embaixo do outro",
      own_themes: "Seus próprios temas: copie o .json de um tema para {d}, mude as cores — ele aparece nesta lista.",
      bad_theme: "Não lido: {f} — {e}", need_path: "Primeiro dê um nome ao arquivo (ex. docs/my.md)",
      error: "Erro: {e}", discard: "O texto não foi salvo. Fechar mesmo assim?", new_doc: "Novo documento",
      wide: "Na página inteira / voltar", newtab: "Abrir numa aba própria (salvo antes, a gaveta fecha)", reload: "Recarregar do disco", overwrite: "Sobrescrever", reload_confirm: "As alterações aqui serão perdidas. Recarregar o arquivo?", reloaded: "Recarregado do disco", conflict_changed: "Não salvo: o arquivo mudou no disco desde que foi aberto aqui (outra aba ou programa)", conflict_exists: "Não salvo: {p} já existe", conflict_gone: "Não salvo: o arquivo foi apagado ou movido",
      no_katex: "as fórmulas ficam em TeX (sem KaTeX nesta página)", no_mermaid: "os diagramas ficam como código (sem mermaid nesta página)",
      ask: "✍︎ Pedir ao modelo", ask_title: "Pedir ao modelo que escreva aqui (Ctrl+K): uma seleção é reescrita, no cursor o texto é inserido",
      where_sel: "Reescrever a seleção ({n} caracteres)", where_cur: "Inserir no cursor (linha {n})", in_section: "seção: {s}",
      req_ph: "O que escrever ou mudar, ex.: descreva o estruturalismo — primeiro por que surgiu, no fim sua crítica principal",
      host: "Host", host_title: "Um endereço do Ollama (127.0.0.1:11434, http://name:11434). Vazio: os modelos desta página",
      reload_title: "Ler os modelos de novo", host_default: "modelos desta página", loading_models: "Lendo os modelos…",
      models_found: "{n} modelos · {h}",
      think: "Pensar", think_title: "Pedir ao modelo que pense primeiro; o pensamento aparece na proposta até a resposta começar",
      thinking_now: "O modelo pensa… {n} caracteres", thought: "pensou {n} caracteres",
      max_title: "Este painel na gaveta inteira; de novo: os dois painéis", split_title: "Arraste para redimensionar; clique duplo: metades",
      ctx: "Contexto", ctx_title: "num_ctx: os tokens que o modelo guarda — o pedido (~2k caracteres ≈ 600 tokens), o pensamento e a resposta. Vazio: 4096, com Pensar 8192",
      predict: "Resposta máx.", predict_title: "num_predict: o máximo de tokens que o modelo escreve (pensamento incluído). Vazio: sem limite nosso",
      no_limit: "sem limite", on: "sim", off: "não",
      sent: "→ {m} @ {h} · num_ctx {c} · num_predict {p} · pensar {k}",
      only_thought: "O modelo só pensou e não chegou à resposta: aumente Contexto (ou Resposta máx.), ou desmarque Pensar",
      cut: "A resposta parou num limite: aumente Contexto ou Resposta máx.",
      model: "Modelo", with_chat: "com o chat", generate: "▶ Gerar", stop: "Parar", writing: "O modelo escreve…",
      prompt_size: "o modelo vê {n} caracteres", proposal: "Proposta (pode editar)", was: "Era → será",
      accept: "Aceitar", again: "De novo", drop: "Descartar", no_models: "Sem modelos: {e}", empty_answer: "O modelo não escreveu nada",
      accepted: "Inserido no documento (Ctrl+Z desfaz)",
      el_h: "Título: # → ## → ### → texto", el_b: "Negrito", el_i: "Itálico", el_code: "Código na linha", el_link: "Link",
      el_ul: "Lista", el_ol: "Lista numerada (a exportação conta)", el_quote: "Citação", el_table: "Tabela",
      el_math: "Fórmula (KaTeX): $…$ em volta de uma seleção numa linha, senão um bloco $$", el_diagram: "Diagrama (mermaid)",
      el_fence: "Bloco de código", el_hr: "Linha", ph_text: "texto", ph_link: "texto do link", ph_col: "Coluna", ph_step: "Passo",
    },
  };

  // the element buttons: [key, label]; "|" a separator (titles: L.*.el_<key>)
  const TOOLS = [["h", "H"], ["b", "<b>B</b>"], ["i", "<i>I</i>"], ["code", "<code>`c`</code>"], ["link", "🔗"], ["|"],
    ["ul", "•&nbsp;—"], ["ol", "1.&nbsp;—"], ["quote", "❝"], ["|"],
    ["table", "▦"], ["math", "∑"], ["diagram", "◇→◇"], ["fence", "{&nbsp;}"], ["hr", "―"]];

  const S = { opts: {}, base: "/khors", lang: "en", path: "", dirty: false, el: null, seq: 0, themes: [], timer: null };

  function t(k, vars) {
    let s = (L[S.lang] && L[S.lang][k]) || L.en[k] || k;
    for (const [a, b] of Object.entries(vars || {})) s = s.replace("{" + a + "}", b);
    return s;
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  // authKey: the sessionStorage key where the host page keeps its Basic login (vyrii: vyrii_creds) — sent by khors
  // itself, so the editor in a tab of its own (↗, no host script there) reaches the host's routes too
  function authHeaders(h) {
    h = h || {};
    try {
      const c = S.opts.authKey && sessionStorage.getItem(S.opts.authKey);
      if (c && !h.Authorization) h.Authorization = "Basic " + c;
    } catch (e) { /* no storage */ }
    return h;
  }
  async function api(path, body) {
    const opt = body === undefined ? { headers: authHeaders() }
      : { method: "POST", headers: authHeaders({ "Content-Type": "application/json" }), body: JSON.stringify(body) };
    const r = await fetch(S.base + path, opt);
    const type = r.headers.get("Content-Type") || "";
    if (!r.ok) {
      let msg = r.status + "", data = null;
      try {
        if (type.includes("json")) { data = await r.json(); msg = data.error || msg; }
        else msg = (await r.text()).replace(/<[^>]+>/g, " ").trim().slice(0, 200);
      } catch (e) { /* keep status */ }
      const err = new Error(msg);
      err.status = r.status; err.data = data;
      throw err;
    }
    return type.includes("json") ? r.json() : r.blob();
  }
  const $ = sel => S.el.querySelector(sel);

  function status(text, kind) {
    const el = $(".kh-status");
    el.textContent = text || "";
    el.className = "kh-status" + (kind ? " kh-" + kind : "");
  }

  function build(full) {
    const el = document.createElement("aside");
    el.className = "kh-drawer" + (full ? " kh-full" : "");
    el.innerHTML = `
      ${full ? "" : '<div class="kh-resizer" title=""></div>'}
      <div class="kh-head">
        <label class="kh-pathlabel"><span data-kt="path">${esc(t("path"))}</span> <input class="kh-path" spellcheck="false" placeholder="docs/my.md"></label>
        <button class="kh-save"><span data-kt="save">${esc(t("save"))}</span></button>
        <label class="kh-check" data-ktt="autosave_title" title="${esc(t("autosave_title"))}"><input type="checkbox" class="kh-autosave"> <span data-kt="autosave">${esc(t("autosave"))}</span></label>
        <span class="kh-status"></span>
        <span class="kh-conflict" hidden><button class="kh-reload"><span data-kt="reload">${esc(t("reload"))}</span></button>
          <button class="kh-overwrite"><span data-kt="overwrite">${esc(t("overwrite"))}</span></button></span>
        <span class="kh-spacer"></span>
        ${full ? "" : `<button class="kh-newtab" data-ktt="newtab" title="${esc(t("newtab"))}">↗</button>
        <button class="kh-wide" data-ktt="wide" title="${esc(t("wide"))}">⛶</button>`}
        <button class="kh-layout" data-ktt="layout" title="${esc(t("layout"))}">⇆</button>
        ${full ? "" : `<button class="kh-close" data-ktt="close" title="${esc(t("close"))}">×</button>`}
      </div>
      <div class="kh-bar">
        <label><span data-kt="theme">${esc(t("theme"))}</span> <select class="kh-theme"></select></label>
        <span class="kh-swatch"></span>
        <span class="kh-info" tabindex="0">ⓘ</span>
        <label class="kh-check"><input type="checkbox" class="kh-numbered"> <span data-kt="numbered">${esc(t("numbered"))}</span></label>
        <button class="kh-odt"><span data-kt="odt">${esc(t("odt"))}</span></button>
        <button class="kh-odp"><span data-kt="odp">${esc(t("odp"))}</span></button>
        <button class="kh-html"><span data-kt="html">${esc(t("html"))}</span></button>
        <span class="kh-links"></span>
        <span class="kh-spacer"></span>
        <button class="kh-askbtn" data-ktt="ask_title" title="${esc(t("ask_title"))}"><span data-kt="ask">${esc(t("ask"))}</span></button>
      </div>
      <div class="kh-tools">${TOOLS.map(([k, label]) =>
        k === "|" ? '<span class="kh-sep"></span>'
          : `<button data-el="${k}" data-ktt="el_${k}" title="${esc(t("el_" + k))}">${label}</button>`).join("")}</div>
      <div class="kh-ask" hidden>
        <div class="kh-where"></div>
        <div class="kh-reqrow">
          <textarea class="kh-req" rows="2" data-ktp="req_ph" placeholder="${esc(t("req_ph"))}"></textarea>
          <button class="kh-go" title="Ctrl+Enter"><span data-kt="generate">${esc(t("generate"))}</span><small>Ctrl+Enter</small></button>
          <button class="kh-stop" hidden><span data-kt="stop">${esc(t("stop"))}</span></button>
        </div>
        <div class="kh-askrow">
          <label><span data-kt="host">${esc(t("host"))}</span> <input class="kh-host" spellcheck="false" data-ktt="host_title" title="${esc(t("host_title"))}"></label>
          <button class="kh-reload" data-ktt="reload_title" title="${esc(t("reload_title"))}">⟳</button>
          <label><span data-kt="model">${esc(t("model"))}</span> <select class="kh-model"></select></label>
          <label class="kh-check" data-ktt="think_title" title="${esc(t("think_title"))}"><input type="checkbox" class="kh-think"> <span data-kt="think">${esc(t("think"))}</span></label>
          <label data-ktt="ctx_title" title="${esc(t("ctx_title"))}"><span data-kt="ctx">${esc(t("ctx"))}</span> <input class="kh-ctx kh-num" type="number" min="512" step="1024" placeholder="4096"></label>
          <label data-ktt="predict_title" title="${esc(t("predict_title"))}"><span data-kt="predict">${esc(t("predict"))}</span> <input class="kh-predict kh-num" type="number" min="1" step="256" data-ktp="no_limit" placeholder="${esc(t("no_limit"))}"></label>
          <label class="kh-check kh-withchat" hidden><input type="checkbox" class="kh-chat" checked> <span data-kt="with_chat">${esc(t("with_chat"))}</span></label>
          <span class="kh-askinfo"></span>
          <span class="kh-spacer"></span>
          <button class="kh-askclose" data-ktt="close" title="${esc(t("close"))}">×</button>
        </div>
        <div class="kh-sent"></div>
        <div class="kh-proposal" hidden>
          <div class="kh-label"><span data-kt="was">${esc(t("was"))}</span></div>
          <div class="kh-diff"></div>
          <div class="kh-label"><span data-kt="proposal">${esc(t("proposal"))}</span></div>
          <textarea class="kh-new" rows="6" spellcheck="false"></textarea>
          <div class="kh-askrow">
            <button class="kh-accept"><span data-kt="accept">${esc(t("accept"))}</span></button>
            <button class="kh-again"><span data-kt="again">${esc(t("again"))}</span></button>
            <button class="kh-drop"><span data-kt="drop">${esc(t("drop"))}</span></button>
          </div>
        </div>
      </div>
      <div class="kh-body kh-side">
        <div class="kh-pane kh-pane-src"><textarea class="kh-src" spellcheck="false"></textarea>
          <button class="kh-max" data-pane="src" data-ktt="max_title" title="${esc(t("max_title"))}">[ ]</button></div>
        <div class="kh-split" data-ktt="split_title" title="${esc(t("split_title"))}"></div>
        <div class="kh-pane kh-pane-prev"><div class="kh-preview md-content"></div>
          <button class="kh-max" data-pane="prev" data-ktt="max_title" title="${esc(t("max_title"))}">[ ]</button></div>
      </div>
      <div class="kh-measure" aria-hidden="true"></div>`;
    document.body.appendChild(el);
    S.el = el;

    $(".kh-src").addEventListener("input", () => { setDirty(true); schedulePreview(); });
    $(".kh-src").addEventListener("keydown", e => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); save(); }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); askOpen(); }
    });
    $(".kh-askbtn").addEventListener("click", askOpen);
    // a saved file's link: fetched, not followed — a host's password goes as a header that only fetch carries
    $(".kh-links").addEventListener("click", async e => {
      const link = e.target.closest("a[data-fmt]");
      if (!link) return;
      e.preventDefault();
      try {
        const r = await fetch(link.href, { credentials: "same-origin", headers: authHeaders() });
        if (!r.ok) throw new Error(r.status + "");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(await r.blob());
        a.download = link.textContent.replace(/\s*↓\s*$/, "");
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 2000);
      } catch (err) {
        status(t("error", { e: err.message }), "err");
      }
    });
    $(".kh-tools").addEventListener("mousedown", e => e.preventDefault());   // keep the text's selection
    $(".kh-tools").addEventListener("click", e => {
      const b = e.target.closest("button[data-el]");
      if (b) element(b.dataset.el);
    });
    $(".kh-askclose").addEventListener("click", askClose);
    $(".kh-drop").addEventListener("click", askClose);
    $(".kh-go").addEventListener("click", generate);
    $(".kh-again").addEventListener("click", generate);
    $(".kh-stop").addEventListener("click", () => S.abort && S.abort.abort());
    $(".kh-accept").addEventListener("click", accept);
    $(".kh-model").addEventListener("change", remember);
    $(".kh-think").addEventListener("change", () => { remember(); ctxHint(); });
    $(".kh-ctx").addEventListener("change", remember);
    $(".kh-predict").addEventListener("change", remember);
    if (prefs().ctx) $(".kh-ctx").value = prefs().ctx;
    if (prefs().predict) $(".kh-predict").value = prefs().predict;
    $(".kh-think").checked = !!prefs().think;
    ctxHint();
    $(".kh-reload").addEventListener("click", () => loadModels(true));
    $(".kh-host").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); loadModels(true); } });
    $(".kh-host").addEventListener("change", () => { remember(); loadModels(true); });
    $(".kh-new").addEventListener("input", () => showDiff());
    $(".kh-req").addEventListener("keydown", e => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); generate(); }
      if (e.key === "Escape") { e.preventDefault(); askClose(); }
    });
    $(".kh-path").addEventListener("input", () => { S.path = $(".kh-path").value.trim(); setDirty(true, true); });
    $(".kh-save").addEventListener("click", () => save());
    $(".kh-reload").addEventListener("click", reload);
    $(".kh-overwrite").addEventListener("click", () => save(true));
    $(".kh-autosave").checked = !!prefs().autosave;
    $(".kh-autosave").addEventListener("change", () => { remember(); if (S.dirty) scheduleAutosave(0); });
    $(".kh-odt").addEventListener("click", () => exportAs("odt"));
    $(".kh-odp").addEventListener("click", () => exportAs("odp"));
    $(".kh-html").addEventListener("click", () => exportAs("html"));
    $(".kh-numbered").addEventListener("change", () => { remember(); schedulePreview(0); });
    $(".kh-theme").addEventListener("change", () => { remember(); showSwatch(); });
    $(".kh-layout").addEventListener("click", () => {
      $(".kh-body").classList.toggle("kh-side");
      remember();
    });
    // [ ] on a pane: that pane alone over the whole drawer; pressed again, both panes as they were
    S.el.querySelectorAll(".kh-max").forEach(b => b.addEventListener("click", () => {
      const body = $(".kh-body"), cls = "kh-max-" + b.dataset.pane;
      const on = !body.classList.contains(cls);
      body.classList.remove("kh-max-src", "kh-max-prev");
      if (on) body.classList.add(cls);
      if (!on || b.dataset.pane === "prev") schedulePreview(0);
      if (on && b.dataset.pane === "src") $(".kh-src").focus();
    }));
    splitter();
    if (!full) {
      $(".kh-close").addEventListener("click", () => Khors.close());
      resizer();
      // ⛶ the drawer over the whole page, pressed again as it was (remembered); ↗ the file in a tab of its own
      if (prefs().wide) S.el.classList.add("kh-wide");
      $(".kh-wide").addEventListener("click", () => { S.el.classList.toggle("kh-wide"); remember(); push(); });
      $(".kh-newtab").addEventListener("click", newTab);
    }
  }

  function remember() {
    try {
      localStorage.setItem("khors-prefs", JSON.stringify({
        theme: $(".kh-theme").value, numbered: $(".kh-numbered").checked, model: $(".kh-model").value || prefs().model,
        think: S.el ? $(".kh-think").checked : !!prefs().think,
        ctx: S.el ? $(".kh-ctx").value.trim() : (prefs().ctx || ""),
        predict: S.el ? $(".kh-predict").value.trim() : (prefs().predict || ""),
        host: S.el ? $(".kh-host").value.trim() : (prefs().host || ""),
        side: $(".kh-body").classList.contains("kh-side"),
        split: S.split === undefined ? prefs().split : S.split,
        autosave: S.el ? $(".kh-autosave").checked : !!prefs().autosave,
        wide: S.el ? S.el.classList.contains("kh-wide") : !!prefs().wide,
      }));
    } catch (e) { /* private mode */ }
  }
  function prefs() {
    try { return JSON.parse(localStorage.getItem("khors-prefs") || "{}"); } catch (e) { return {}; }
  }

  function resizer() {
    const handle = $(".kh-resizer");
    const set = w => { S.el.style.width = Math.max(360, Math.min(w, window.innerWidth * 0.96)) + "px"; push(); };
    try { const w = +localStorage.getItem("khors-w"); if (w) set(w); } catch (e) { /* ignore */ }
    handle.addEventListener("mousedown", e => {
      e.preventDefault();
      const move = ev => set(window.innerWidth - ev.clientX);
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
        try { localStorage.setItem("khors-w", parseInt(S.el.style.width, 10)); } catch (e) { /* ignore */ }
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
    });
    handle.addEventListener("dblclick", () => { S.el.style.width = ""; push(); try { localStorage.removeItem("khors-w"); } catch (e) { /* ignore */ } });
  }

  // the empty Context field says what will be sent: 4096, or 8192 with Thinking
  function ctxHint() {
    $(".kh-ctx").placeholder = $(".kh-think").checked ? "8192" : "4096";
  }

  // the splitter between the text and the preview: dragged (across or down, as the layout is), remembered;
  // a double click halves again
  function setSplit(f) {
    const body = $(".kh-body");
    if (!f) { body.style.removeProperty("--kh-a"); body.style.removeProperty("--kh-b"); return; }
    body.style.setProperty("--kh-a", f + "fr");
    body.style.setProperty("--kh-b", (1 - f) + "fr");
  }
  function splitter() {
    const bar = $(".kh-split"), body = $(".kh-body");
    setSplit(prefs().split);
    bar.addEventListener("mousedown", e => {
      e.preventDefault();
      const r = body.getBoundingClientRect(), side = body.classList.contains("kh-side");
      body.classList.add("kh-dragging");
      const move = ev => {
        const f = side ? (ev.clientX - r.left) / r.width : (ev.clientY - r.top) / r.height;
        S.split = Math.round(Math.max(0.12, Math.min(0.88, f)) * 1000) / 1000;
        setSplit(S.split);
      };
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
        body.classList.remove("kh-dragging");
        remember();
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
    });
    bar.addEventListener("dblclick", () => { S.split = 0; setSplit(0); remember(); });
  }

  // push: the host's page makes room for the drawer (a split screen beside a chat) instead of lying under it
  function push() {
    if (S.el && S.opts.push && !S.opts.full && !S.el.style.width) S.el.style.width = Math.round(window.innerWidth * 0.5) + "px";
    document.body.style.marginRight = S.el && S.opts.push && !S.opts.full ? S.el.offsetWidth + "px" : "";
  }
  window.addEventListener("resize", () => { if (S.el) push(); });

  function setDirty(d, pathOnly) {
    S.dirty = d;
    if (d) status(t("unsaved"), "warn");
    if (d && !pathOnly) scheduleAutosave();
    if (d && !pathOnly && typeof S.opts.onChange === "function") try { S.opts.onChange(); } catch (e) { /* the host's */ }
  }

  // AutoSave (off by default, remembered): a second after the last change the text is saved as Save would; not
  // without a file name (no error, no focus taken), one save at a time — a change during a save is saved after it
  function scheduleAutosave(delay) {
    clearTimeout(S.autoTimer);
    if (!S.el || !$(".kh-autosave").checked) return;
    S.autoTimer = setTimeout(autosave, delay === undefined ? 1000 : delay);
  }
  async function autosave() {
    if (!S.el || !S.dirty || !$(".kh-autosave").checked || S.conflict) return;
    if (typeof S.opts.save !== "function" && !S.path) return;
    if (S.saving) { scheduleAutosave(); return; }
    await save();
  }

  // a theme's line: a plain string as it is, of {en, uk, …} the page's language (else English); names stay as they are
  function aboutText(a) {
    if (!a || typeof a !== "object") return a || "";
    return a[S.lang] || a.en || Object.values(a)[0] || "";
  }

  async function loadThemes() {
    const data = await api("/themes");
    S.themes = data.themes;
    S.themeData = data;
    const sel = $(".kh-theme");
    const p = prefs();
    renderThemes();
    if (p.theme && data.themes.some(th => th.name === p.theme)) sel.value = p.theme;
    else if (data.themes.some(th => th.name === "strict")) sel.value = "strict";
    $(".kh-numbered").checked = !!p.numbered;
    if (p.side === false) $(".kh-body").classList.remove("kh-side");
    showSwatch();
  }

  // the list and the ⓘ in the current language (again after setLang; the choice kept)
  function renderThemes() {
    const data = S.themeData;
    if (!data) return;
    const sel = $(".kh-theme"), was = sel.value;
    sel.innerHTML = data.themes.map(th =>
      `<option value="${esc(th.name)}" title="${esc(aboutText(th.about))}">${esc(th.name)}${th.own ? " ★" : ""}</option>`).join("");
    if (was) sel.value = was;
    let info = t("own_themes", { d: data.folder });
    for (const b of data.problems || []) info += "\n" + t("bad_theme", { f: b.file, e: b.error });
    $(".kh-info").title = info;
    $(".kh-info").classList.toggle("kh-err", (data.problems || []).length > 0);
  }

  // the drawer's texts, tooltips and placeholders in the current language; the document, the proposal and the
  // choices stay as they are. A passing status line stays in the language it was written in.
  function relabel() {
    if (!S.el) return;
    S.el.querySelectorAll("[data-kt]").forEach(e => { e.textContent = t(e.dataset.kt); });
    S.el.querySelectorAll("[data-ktt]").forEach(e => { e.title = t(e.dataset.ktt); });
    S.el.querySelectorAll("[data-ktp]").forEach(e => { e.placeholder = t(e.dataset.ktp); });
    renderThemes();
    showSwatch();
    if (S.ask && !$(".kh-ask").hidden) whereText();
    if (S.dirty && $(".kh-status").classList.contains("kh-warn")) status(t("unsaved"), "warn");
  }

  function showSwatch() {
    const th = S.themes.find(x => x.name === $(".kh-theme").value);
    if (!th) return;
    $(".kh-swatch").innerHTML = [th.bg, th.text, th.accent].map(c => `<i style="background:${esc(c)}"></i>`).join("");
    $(".kh-swatch").title = aboutText(th.about);
  }

  function schedulePreview(delay) {
    clearTimeout(S.timer);
    S.timer = setTimeout(preview, delay === undefined ? 350 : delay);
  }

  async function preview() {
    const box = $(".kh-preview");
    try {
      const r = await api("/preview", { text: $(".kh-src").value, numbered: $(".kh-numbered").checked });
      box.innerHTML = r.html;
      drawMath(box);
      if (window.mermaid) {
        try { await window.mermaid.run({ nodes: box.querySelectorAll("pre.mermaid") }); } catch (e) { /* bad diagram: its source stays */ }
      }
    } catch (e) {
      box.textContent = t("error", { e: e.message });
    }
  }

  function drawMath(box) {
    if (!window.katex) return;
    box.querySelectorAll(".kh-math").forEach(el => {
      try {
        window.katex.render(el.dataset.tex, el, { displayMode: el.dataset.display === "1", throwOnError: false });
      } catch (e) { /* the TeX stays */ }
    });
  }

  function isDark(hex) {
    const n = parseInt(hex.slice(1), 16);
    const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    return (0.299 * r + 0.587 * g + 0.114 * b) < 128;
  }

  // LibreOffice reads an SVG's attributes, not its <style> sheet (mermaid colours everything by CSS: the
  // shapes came out black, the labels unseen) — the browser has the computed style: put it on each element
  const SVG_PROPS = ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray",
    "opacity", "font-family", "font-size", "font-weight", "font-style", "text-anchor", "dominant-baseline",
    "marker-end", "marker-start"];
  function inlineStyles(svgText) {
    const box = $(".kh-measure");
    box.innerHTML = svgText;
    const svg = box.querySelector("svg");
    if (!svg) { box.innerHTML = ""; return svgText; }
    svg.querySelectorAll("*").forEach(el => {
      if (["style", "title", "desc", "defs"].includes(el.tagName.toLowerCase())) return;
      const cs = getComputedStyle(el);
      for (const p of SVG_PROPS) {
        let v = cs.getPropertyValue(p);
        if (!v || v === "normal" || v === "auto") continue;
        if (p === "font-family") v = v.split(",")[0].replace(/["']/g, "").trim() || "sans-serif";
        el.setAttribute(p, v.trim());
      }
    });
    svg.querySelectorAll("style").forEach(s => s.remove());
    // a size LibreOffice can use: the viewBox's, not "100%"
    const vb = (svg.getAttribute("viewBox") || "").split(/[\s,]+/).map(Number);
    if (vb.length === 4 && vb[2] > 0) { svg.setAttribute("width", vb[2]); svg.setAttribute("height", vb[3]); }
    svg.removeAttribute("style");
    const out = new XMLSerializer().serializeToString(svg);
    box.innerHTML = "";
    return out;
  }

  async function drawForExport(text) {
    const sc = await api("/scan", { text });
    const math = {}, diagrams = [], notes = [];
    const box = $(".kh-measure");
    if (sc.math.length && !window.katex) notes.push(t("no_katex"));
    if (window.katex) {
      for (const m of sc.math) {
        try {
          const mathml = window.katex.renderToString(m.tex, { output: "mathml", displayMode: m.display, throwOnError: false });
          box.innerHTML = window.katex.renderToString(m.tex, { displayMode: false, throwOnError: false });
          const r = (box.querySelector(".katex") || box).getBoundingClientRect();
          math[(m.display ? "D|" : "I|") + m.tex] = { mathml, w: r.width, h: r.height };
        } catch (e) { /* this one stays as TeX */ }
      }
      box.innerHTML = "";
    }
    if (sc.mermaid.length && !window.mermaid) notes.push(t("no_mermaid"));
    const th = S.themes.find(x => x.name === $(".kh-theme").value);
    const mtheme = th && isDark(th.bg) ? "dark" : "default";
    for (const src of sc.mermaid) {
      if (!window.mermaid) { diagrams.push(null); continue; }
      try {
        const init = `%%{init: {"theme": "${mtheme}", "htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%\n`;
        const out = await window.mermaid.render("khors-d" + (++S.seq), init + src);
        diagrams.push(inlineStyles(out.svg));
      } catch (e) {
        diagrams.push(null);
        document.querySelectorAll("#dkhors-d" + S.seq + ", #khors-d" + S.seq).forEach(n => n.remove());
      }
    }
    return { math, diagrams, notes };
  }

  // The overwrite check: a save carries the version of the file this page opened (base; "" = no file was there,
  // or the path was changed to another file) — the server refuses (409) when the file on disk is another now
  // (another tab, another program): nothing written, AutoSave stops, Reload / Overwrite are offered.
  // force (Overwrite) = no base. A host that keeps the file itself (opts.save) checks nothing here.
  async function save(force) {
    if (typeof S.opts.save !== "function" && !S.path) { status(t("need_path"), "err"); $(".kh-path").focus(); return false; }
    const el = S.el, text = $(".kh-src").value;
    S.saving = true;
    status(t("saving"));
    try {
      if (typeof S.opts.save === "function") {           // the host keeps the file (alkonost: a plan item, a spec)
        await S.opts.save(text);
      } else {
        const req = { path: S.path, text };
        if (!force) {
          const base = S.path === S.loadedPath ? S.version : "";
          if (base !== null) req.base = base;
        }
        const r = await api("/doc", req);
        if (S.el === el) {
          S.path = r.path; $(".kh-path").value = r.path;
          S.loadedPath = r.path; S.version = r.version === undefined ? null : r.version;
          setConflict(null);
        }
        if (S.opts.onSaved) try { S.opts.onSaved(r.path); } catch (e) { /* the host's */ }
      }
      if (S.el !== el) return true;                      // the drawer was closed or opened anew meanwhile
      S.dirty = $(".kh-src").value !== text;
      if (S.dirty) { status(t("unsaved"), "warn"); scheduleAutosave(); }
      else status(t("saved"), "ok");
      return true;
    } catch (e) {
      if (S.el === el) {
        if (e.status === 409 && e.data && e.data.conflict) setConflict(e.data.conflict);
        else status(t("error", { e: e.message }), "err");
      }
      return false;
    } finally {
      S.saving = false;
    }
  }

  function setConflict(kind) {
    S.conflict = kind || null;
    $(".kh-conflict").hidden = !kind;
    if (kind) {
      clearTimeout(S.autoTimer);
      status(t("conflict_" + kind, { p: S.path }), "err");
    }
  }

  // Reload: the file as it is on disk now (this page's changes are lost: asked first)
  async function reload() {
    if (S.dirty && !window.confirm(t("reload_confirm"))) return;
    const el = S.el;
    try {
      const r = await api("/doc?path=" + encodeURIComponent(S.path));
      if (S.el !== el) return;
      $(".kh-src").value = r.text;
      S.loadedPath = r.path; S.version = r.version;
      S.dirty = false;
      setConflict(null);
      status(t("reloaded"), "ok");
      preview();
    } catch (e) {
      if (S.el === el) status(t("error", { e: e.message }), "err");
    }
  }

  // ↗: the file in a browser tab of its own — the full-width editor page of the same host (saved first; the drawer
  // closes, so the file is not open twice). window.open without noopener: the tab gets a copy of sessionStorage
  // (the host's login, authKey).
  async function newTab() {
    if (typeof S.opts.save === "function") return;        // the host's own item: no page of its own
    if (!S.path) { status(t("need_path"), "err"); $(".kh-path").focus(); return; }
    if (S.dirty && !(await save())) return;
    const q = new URLSearchParams({ path: S.path, lang: S.lang });
    if (S.opts.authKey) q.set("auth", S.opts.authKey);
    window.open(S.base + "/?" + q.toString(), "_blank");
    Khors.close();
  }

  async function exportAs(fmt) {
    const text = $(".kh-src").value;
    status(t("exporting", { f: fmt.toUpperCase() }));
    try {
      if ((S.path || S.opts.save) && S.dirty && !(await save())) return;
      const drawn = await drawForExport(text);
      const req = { text, format: fmt, theme: $(".kh-theme").value, numbered: $(".kh-numbered").checked,
                    math: drawn.math, diagrams: drawn.diagrams };
      if (S.path && !S.opts.save) req.path = S.path;
      else req.name = S.opts.name || "document";
      const r = await api("/export", req);
      if (r instanceof Blob) {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(r);
        a.download = (S.opts.name || "document") + "." + fmt;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 2000);
        status(t("exported", { p: (S.opts.name || "document") + "." + fmt }) + (drawn.notes.length ? " — " + drawn.notes.join("; ") : ""), "ok");
      } else {
        status(t("exported", { p: r.saved }) + (drawn.notes.length ? " — " + drawn.notes.join("; ") : ""), "ok");
        if (S.opts.onSaved) try { S.opts.onSaved(r.saved); } catch (e) { /* the host's */ }
        const links = $(".kh-links");
        links.querySelectorAll(`[data-fmt="${fmt}"]`).forEach(n => n.remove());
        links.insertAdjacentHTML("beforeend",
          `<a data-fmt="${fmt}" href="${esc(r.download)}">${esc(r.saved.split("/").pop())} ↓</a>`);
      }
    } catch (e) {
      status(t("error", { e: e.message }), "err");
    }
  }


  // ── element buttons (step 3): markdown put in by hand, the browser's undo kept ──
  // A line element (heading, list, quote) acts on the lines the selection touches; an inline one (bold, italic,
  // code, link, formula) wraps the selection; a block (table, formula, diagram, code, rule) goes in on its own
  // lines at the cursor. Numbers are never typed: a numbered list is "1." on every line, the export counts.

  function replaceRange(src, start, end, text, selFrom, selTo) {
    if (src.readOnly) return;
    src.focus();
    src.setSelectionRange(start, end);
    if (!document.execCommand || !document.execCommand("insertText", false, text)) src.setRangeText(text, start, end, "end");
    if (selFrom !== undefined) src.setSelectionRange(start + selFrom, start + (selTo === undefined ? selFrom : selTo));
    setDirty(true);
    schedulePreview();
  }

  function lineEdit(src, fn) {
    const v = src.value;
    let s = src.selectionStart, e = src.selectionEnd;
    s = v.lastIndexOf("\n", s - 1) + 1;
    if (e > s && v[e - 1] === "\n") e--;
    const nl = v.indexOf("\n", e);
    e = nl < 0 ? v.length : nl;
    const lines = v.slice(s, e).split("\n");
    const out = fn(lines).join("\n");
    if (!v.slice(s, e).trim()) replaceRange(src, s, e, out, out.length);   // an empty line: the cursor after the marker
    else replaceRange(src, s, e, out, 0, out.length);
  }

  function wrap(src, left, right, placeholder) {
    const s = src.selectionStart, e = src.selectionEnd, v = src.value;
    const sel = v.slice(s, e);
    if (sel && sel.startsWith(left) && sel.endsWith(right) && sel.length >= left.length + right.length) {
      replaceRange(src, s, e, sel.slice(left.length, sel.length - right.length));      // the second press unwraps
      return;
    }
    const inner = sel || placeholder;
    replaceRange(src, s, e, left + inner + right, left.length, left.length + inner.length);
  }

  function block(src, text, selFrom, selTo) {
    const s = src.selectionStart, e = src.selectionEnd, v = src.value;
    const before = v.slice(0, s), after = v.slice(e);
    const pre = before === "" ? "" : "\n".repeat(Math.max(0, 2 - before.match(/\n*$/)[0].length));
    const post = after === "" ? "\n" : "\n".repeat(Math.max(0, 2 - after.match(/^\n*/)[0].length));
    replaceRange(src, s, e, pre + text + post, pre.length + selFrom, pre.length + (selTo === undefined ? selFrom : selTo));
  }

  const ITEM_RE = /^(\s*)([-*+]|\d+[.)])\s+/;

  function element(k) {
    const src = $(".kh-src");
    if (src.readOnly) return;
    const sel = src.value.slice(src.selectionStart, src.selectionEnd);
    switch (k) {
      case "h": lineEdit(src, ls => ls.map(l => {            // # -> ## -> ### -> plain -> #
        const m = l.match(/^(#{1,6})\s+(.*)$/);
        if (!m) return "# " + l;
        return m[1].length >= 3 ? m[2] : "#" + m[1] + " " + m[2];
      })); break;
      case "b": wrap(src, "**", "**", t("ph_text")); break;
      case "i": wrap(src, "*", "*", t("ph_text")); break;
      case "code": wrap(src, "`", "`", "code"); break;
      case "link": {
        const s = src.selectionStart, e = src.selectionEnd, txt = sel || t("ph_link");
        replaceRange(src, s, e, `[${txt}](https://)`, txt.length + 3, txt.length + 11); break;
      }
      case "ul": case "ol": lineEdit(src, ls => {
        const want = k === "ul" ? "- " : "1. ";
        if (!ls.some(l => l.trim())) return [want];                  // an empty line: start an item
        const all = ls.filter(l => l.trim()).every(l => k === "ul" ? /^\s*[-*+]\s/.test(l) : /^\s*\d+[.)]\s/.test(l));
        return ls.map(l => !l.trim() ? l : all ? l.replace(ITEM_RE, "$1") : l.replace(ITEM_RE, "$1").replace(/^(\s*)/, "$1" + want));
      }); break;
      case "quote": lineEdit(src, ls => {
        if (!ls.some(l => l.trim())) return ["> "];
        const all = ls.filter(l => l.trim()).every(l => /^>\s?/.test(l));
        return ls.map(l => all ? l.replace(/^>\s?/, "") : "> " + l);
      }); break;
      case "math": if (sel && !sel.includes("\n")) wrap(src, "$", "$", "x");
        else block(src, "$$\n" + (sel || "a^2 + b^2 = c^2") + "\n$$", 3, 3 + (sel || "a^2 + b^2 = c^2").length); break;
      case "table": {
        const tb = `| ${t("ph_col")} 1 | ${t("ph_col")} 2 | ${t("ph_col")} 3 |\n|---|---|---|\n|  |  |  |\n|  |  |  |`;
        block(src, tb, 2, 2 + t("ph_col").length + 2); break;
      }
      case "diagram": {
        const d = "```mermaid\nflowchart LR\n  A[" + t("ph_step") + " 1] --> B[" + t("ph_step") + " 2]\n  B --> C[" + t("ph_step") + " 3]\n```";
        block(src, d, 11, 11 + "flowchart LR".length); break;
      }
      case "fence": block(src, "```\n" + (sel || "") + "\n```", 4, 4 + sel.length); break;
      case "hr": block(src, "---", 3); break;
    }
  }

  // ── the model writes here (step 2) ────────────────────────────────────────
  // The place is fixed when the panel opens (the selection, else the cursor); the document is read-only until
  // the proposal is accepted or dropped, so the place cannot move under it.

  // host: empty = the host app's models (vyrii: its backends and queue; alkonost: its Settings); an Ollama
  // address typed here = that machine's models (remembered in this browser); ⟳ / Enter reads them again
  async function loadModels(force) {
    const sel = $(".kh-model");
    if (sel.options.length && !force) return;
    const hostIn = $(".kh-host");
    if (!force && !hostIn.value && prefs().host) hostIn.value = prefs().host;
    const typed = hostIn.value.trim();
    const was = sel.value;
    sel.innerHTML = "";
    $(".kh-askinfo").textContent = t("loading_models");
    try {
      const r = await api("/models" + (typed ? "?host=" + encodeURIComponent(typed) : ""));
      hostIn.placeholder = r.host || t("host_default");
      if (!r.models.length) { $(".kh-askinfo").textContent = t("no_models", { e: r.error || "—" }); return; }
      $(".kh-askinfo").textContent = t("models_found", { n: r.models.length, h: typed || r.host || t("host_default") });
      const host = typeof S.opts.model === "function" ? S.opts.model() : S.opts.model;   // the host's current model
      const want = [was, host, prefs().model, r.default].find(m => m && r.models.includes(m));
      sel.innerHTML = r.models.map(m => `<option>${esc(m)}</option>`).join("");
      if (want) sel.value = want;
      remember();                                        // the host typed (or cleared) is kept for the next time
    } catch (e) {
      $(".kh-askinfo").textContent = t("no_models", { e: e.message });
    }
  }

  function whereText() {
    const { start, end } = S.ask, line = $(".kh-src").value.slice(0, start).split("\n").length;
    $(".kh-where").textContent = end > start ? t("where_sel", { n: end - start }) : t("where_cur", { n: line });
  }

  function askOpen() {
    const src = $(".kh-src");
    if (S.ask && S.ask.busy) return;
    const start = src.selectionStart, end = src.selectionEnd;
    S.ask = { start, end, was: src.value.slice(start, end), busy: false };
    whereText();
    $(".kh-ask").hidden = false;
    $(".kh-proposal").hidden = true;
    $(".kh-withchat").hidden = typeof S.opts.context !== "function";
    src.readOnly = true;
    src.classList.add("kh-locked");
    // keep the place in sight: the line a few lines from the top of the text
    const lh = parseFloat(getComputedStyle(src).lineHeight) || 20;
    const line = src.value.slice(0, start).split("\n").length;
    src.scrollTop = Math.max(0, (line - 4) * lh);
    loadModels();
    $(".kh-req").focus();
  }

  function askClose() {
    if (S.abort) S.abort.abort();
    S.ask = null;
    $(".kh-ask").hidden = true;
    const src = $(".kh-src");
    src.readOnly = false;
    src.classList.remove("kh-locked");
    src.focus();
  }

  async function generate() {
    if (!S.ask || S.ask.busy) return;
    const request = $(".kh-req").value.trim();
    const model = $(".kh-model").value;
    if (!request) { $(".kh-req").focus(); return; }
    const body = { text: $(".kh-src").value, start: S.ask.start, end: S.ask.end, request, model };
    const host = $(".kh-host").value.trim();
    if (host) body.host = host;
    if ($(".kh-think").checked) body.think = true;
    if ($(".kh-ctx").value.trim()) body.num_ctx = +$(".kh-ctx").value;
    if ($(".kh-predict").value.trim()) body.num_predict = +$(".kh-predict").value;
    if (typeof S.opts.context === "function" && $(".kh-chat").checked) {
      try { body.chat = S.opts.context() || []; } catch (e) { /* the host's */ }
    }
    S.ask.busy = true;
    S.abort = new AbortController();
    $(".kh-go").hidden = true; $(".kh-stop").hidden = false;
    $(".kh-proposal").hidden = false;
    $(".kh-new").value = ""; $(".kh-new").readOnly = true;
    $(".kh-askinfo").textContent = t("writing");
    showDiff();
    let answer = "", error = "", thinking = "", meta = "", cut = false;
    try {
      const r = await fetch(S.base + "/generate", { method: "POST", headers: { "Content-Type": "application/json" },
                                                    body: JSON.stringify(body), signal: S.abort.signal });
      if (!r.ok) {
        let msg = r.status + "";
        try { msg = (await r.json()).error || msg; } catch (e) { /* keep */ }
        throw new Error(msg);
      }
      const reader = r.body.getReader(), dec = new TextDecoder();
      let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, i); buf = buf.slice(i + 1);
          if (!line.trim()) continue;
          const d = JSON.parse(line);
          if (d.meta) {
            meta = t("prompt_size", { n: d.meta.chars }) + (d.meta.where ? " · " + t("in_section", { s: d.meta.where }) : "");
            // what went to the model, in so many words
            $(".kh-sent").textContent = t("sent", {
              m: d.meta.model, h: d.meta.host || "—", c: d.meta.num_ctx,
              p: d.meta.num_predict || t("no_limit"), k: d.meta.think ? t("on") : t("off") });
            $(".kh-askinfo").textContent = t("writing") + " · " + meta;
          }
          // the thinking is written into the proposal while the model thinks (greyed); the answer's first words
          // replace it — nothing of it goes into the document
          if (d.think) {
            thinking += d.think;
            if (!answer.trim()) {
              const box = $(".kh-new");
              box.classList.add("kh-thinking");
              box.value = thinking;
              box.scrollTop = box.scrollHeight;
              $(".kh-askinfo").textContent = t("thinking_now", { n: thinking.length });
            }
          }
          if (d.t) {
            answer += d.t;
            if (answer.trim()) {
              if ($(".kh-new").classList.contains("kh-thinking")) $(".kh-askinfo").textContent = t("writing") + " · " + meta;
              $(".kh-new").classList.remove("kh-thinking");
              $(".kh-new").value = clean(answer);
            }
          }
          if (d.error) error = d.error;
          if (d.cut) cut = true;
        }
      }
    } catch (e) {
      if (e.name !== "AbortError") error = e.message;
    }
    S.ask && (S.ask.busy = false);
    S.abort = null;
    $(".kh-go").hidden = false; $(".kh-stop").hidden = true;
    $(".kh-new").readOnly = false;
    $(".kh-new").classList.remove("kh-thinking");
    $(".kh-new").value = clean(answer);
    const info = meta + (thinking ? " · " + t("thought", { n: thinking.length }) : "");
    // the answer did not come (or stopped): say which limit to raise
    let why = "";
    if (!error && thinking && !answer.trim()) why = t("only_thought");
    else if (!error && cut) why = t("cut");
    $(".kh-askinfo").textContent = error ? t("error", { e: error })
      : why ? why : (answer.trim() ? info : t("empty_answer"));
    $(".kh-askinfo").classList.toggle("kh-warn", !!why);
    showDiff();
  }

  // the same clean-up as khors.assist.clean: a fence around the whole answer, a "Here is…" line, <think>
  function clean(a) {
    a = (a || "").replace(/<think>[\s\S]*?(<\/think>|$)/g, "").replace(/^\n+|\n+$/g, "");
    a = a.replace(/^\s*(here(?:'s| is)[^\n]*:|sure[^\n]*[:.!]|certainly[^\n]*[:.!]|ось[^\n]*:|звісно[^\n]*[:.!])\s*\n/i, "");
    const m = a.match(/^\s*```[\w-]*\s*\n([\s\S]*)\n\s*```\s*$/);
    if (m && !m[1].includes("```")) a = m[1];
    return a.replace(/^<<<\s*\n|\n\s*>>>\s*$/g, "").replace(/^\n+|\n+$/g, "");
  }

  // a word diff "was -> becomes" (LCS over words; a long text shows the new one only)
  function showDiff() {
    const box = $(".kh-diff");
    if (!S.ask) return;
    const was = S.ask.was, now = $(".kh-new").value;
    if (!was) { box.innerHTML = `<ins>${esc(now)}</ins>`; return; }
    const a = was.split(/(\s+)/), b = now.split(/(\s+)/);
    if (a.length * b.length > 600000) { box.innerHTML = `<del>${esc(was)}</del><br><ins>${esc(now)}</ins>`; return; }
    const n = a.length, m = b.length, L = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
      L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    let i = 0, j = 0, out = "";
    while (i < n && j < m) {
      if (a[i] === b[j]) { out += esc(a[i]); i++; j++; }
      else if (L[i + 1][j] >= L[i][j + 1]) { out += `<del>${esc(a[i])}</del>`; i++; }
      else { out += `<ins>${esc(b[j])}</ins>`; j++; }
    }
    while (i < n) out += `<del>${esc(a[i++])}</del>`;
    while (j < m) out += `<ins>${esc(b[j++])}</ins>`;
    box.innerHTML = out;
  }

  // where the new text meets the old: a block at a line start gets its blank lines; a piece inside a line, a space
  function joined(text, start, end, piece) {
    const before = text.slice(0, start), after = text.slice(end);
    const was = text.slice(start, end);
    if (was) {                                    // a rewrite keeps the selection's own edges
      const lead = was.match(/^\s*/)[0], trail = was.match(/\s*$/)[0];
      return lead + piece.trim() + trail;
    }
    const atLineStart = before === "" || before.endsWith("\n");
    const block = atLineStart || /\n/.test(piece) || /^(#{1,6}\s|[-*+]\s|\d+[.)]\s|\||>|```|\$\$)/.test(piece);
    if (!block) {
      return (before && !/\s$/.test(before) ? " " : "") + piece.trim() + (after && !/^[\s.,;:!?)]/.test(after) ? " " : "");
    }
    const nlBefore = before === "" ? 2 : (before.match(/\n*$/)[0].length);
    const nlAfter = after === "" ? 2 : (after.match(/^\n*/)[0].length);
    const tail = after === "" ? "\n" : "\n".repeat(Math.max(0, 2 - nlAfter));
    return "\n".repeat(Math.max(0, 2 - nlBefore)) + piece.trim() + tail;
  }

  function accept() {
    if (!S.ask || S.ask.busy) return;
    const piece = $(".kh-new").value;
    if (!piece.trim() && !S.ask.was) { askClose(); return; }
    const src = $(".kh-src");
    const { start, end } = S.ask;
    const ins = piece.trim() ? joined(src.value, start, end, piece) : "";
    src.readOnly = false;
    src.classList.remove("kh-locked");
    src.focus();
    src.setSelectionRange(start, end);
    // insertText keeps the browser's undo (Ctrl+Z); setRangeText where it is not supported
    if (!document.execCommand || !document.execCommand("insertText", false, ins)) src.setRangeText(ins, start, end, "end");
    S.ask = null;
    $(".kh-ask").hidden = true;
    setDirty(true);
    status(t("accepted"), "ok");
    schedulePreview(0);
  }

  function pickLang(l) {
    l = String(l || document.documentElement.lang || navigator.language || "en").slice(0, 2).toLowerCase();
    return L[l] ? l : "en";
  }

  const Khors = {
    async open(opts) {
      opts = opts || {};
      S.opts = opts;
      if (S.el && S.dirty && !window.confirm(t("discard"))) return;
      if (S.el) { S.el.remove(); S.el = null; }
      S.base = opts.base || S.base;
      S.lang = pickLang(opts.lang);
      build(!!opts.full);
      S.path = opts.path || "";
      $(".kh-path").value = S.path;
      if (opts.save) {                                   // the host's file: its title instead of a path field
        $(".kh-pathlabel").innerHTML = `<b>${esc(opts.title || opts.name || "")}</b>`;
      }
      S.dirty = false;
      S.conflict = null;
      S.loadedPath = S.path;
      S.version = null;                                  // unknown: the first save is not checked
      if ($(".kh-newtab")) $(".kh-newtab").hidden = !!opts.save;      // the host's own item: no page of its own
      if (opts.full && S.path) document.title = S.path.split("/").pop() + " — Khors";
      push();
      try { await loadThemes(); } catch (e) { status(t("error", { e: e.message }), "err"); }
      let text = opts.text;
      if (text === undefined && S.path) {
        try {
          const r = await api("/doc?path=" + encodeURIComponent(S.path));
          text = r.text;
          if (r.version !== undefined) S.version = r.version;
        } catch (e) {
          text = "";
          if (e.status === 404) S.version = "";            // a new file: saving it must not overwrite one made meanwhile
          status(e.message === "no such file" ? t("new_doc") : t("error", { e: e.message }), e.message === "no such file" ? "" : "err");
        }
      }
      $(".kh-src").value = text || "";
      preview();
      $(".kh-src").focus();
      return Khors;
    },
    close() {
      if (!S.el) return;
      // AutoSave on and a change not saved yet (the last second's typing): save it, then close; a failed save asks
      if (S.dirty && $(".kh-autosave").checked && (typeof S.opts.save === "function" || S.path)) {
        clearTimeout(S.autoTimer);
        const el = S.el;
        save().then(() => { if (S.el === el && (!S.dirty || window.confirm(t("discard")))) { S.dirty = false; Khors.close(); } });
        return;
      }
      if (S.dirty && !window.confirm(t("discard"))) return;
      S.el.remove();
      S.el = null;
      S.dirty = false;
      push();
      if (typeof S.opts.onClose === "function") try { S.opts.onClose(); } catch (e) { /* the host's */ }
    },
    isOpen() { return !!S.el; },
    // the host changed its language: the open drawer follows at once, the next open starts in it
    setLang(lang) {
      S.opts.lang = lang;
      S.lang = pickLang(lang);
      relabel();
    },
    path() { return S.el ? S.path : ""; },
    // the text as it is in the editor now, saved or not ("" when closed) — a host's chat sends it to its model
    text() { return S.el ? $(".kh-src").value : ""; },
    // put a text (a chat answer) into the document at the cursor, as a block; false when it cannot
    insert(text) {
      if (!S.el || !text) return false;
      const src = $(".kh-src");
      if (src.readOnly) return false;
      const piece = String(text).trim();
      block(src, piece, piece.length);
      status(t("accepted"), "ok");
      return true;
    },
  };

  window.addEventListener("beforeunload", e => { if (S.el && S.dirty) { e.preventDefault(); e.returnValue = ""; } });
  window.Khors = Khors;
})();
