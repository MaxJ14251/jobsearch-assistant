// Fills the application form on this page when you ask, from your own
// dashboard, and shows what it did (plan 30, ADR 0031).
//
// It never submits: no submit() or requestSubmit(), no synthetic clicks or
// key presses, nothing in a CAPTCHA frame. You review the real form and press
// the page's own Submit. tests/test_extension.py holds this file to that.
"use strict";

(function () {
  if (window.__jsaFillLoaded) return;
  window.__jsaFillLoaded = true;
  const F = globalThis.JSAFill;
  if (!F) return;

  const host = location.hostname;
  // The fixture forms in test/forms/ load this file as a page script on a
  // local server, and say which board and posting they stand for. Installed,
  // it runs in Chrome's isolated world, where no page can set these, and its
  // manifest never runs it on a local address anyway.
  const LOCAL = ["", "localhost", "127.0.0.1"].includes(host);
  const BOARD = host.endsWith("greenhouse.io") ? "greenhouse"
    : host === "jobs.lever.co" ? "lever"
    : host === "jobs.ashbyhq.com" ? "ashby"
    : LOCAL ? window.__jsaTestBoard || null : null;
  if (!BOARD) return;

  // The dashboard's status colours, on the employer's own form.
  const AMBER = "2px solid #E9A800";         // left for you
  const GREEN = "2px solid rgba(11, 122, 101, 0.55)";  // filled
  const BLUE = "2px dashed #0789BC";         // an answer you chose: review it

  let data = null;           // the dashboard's /ext/fill answer
  let undo = [];             // what to put back
  let attached = { resume: null, cover_letter: null };
  let openQuestions = [];    // {el, label, maxlength, required, box, status}
  const inserted = new Map(); // label -> {text, source} you chose with Use this

  function ask(message) {
    // After the extension is reloaded, a tab opened before it keeps this
    // script but loses its line to the extension: say so plainly.
    if (!globalThis.chrome || !chrome.runtime || !chrome.runtime.sendMessage) {
      return Promise.reject(new Error("The extension was reloaded since this page " +
                                      "opened. Refresh the page (F5), then try again."));
    }
    return chrome.runtime.sendMessage(message).then((answer) => {
      if (!answer || !answer.ok) throw new Error((answer && answer.error) || "No answer.");
      return answer.result;
    });
  }

  // --- the form ---------------------------------------------------------------

  function visible(el) {
    if (el.disabled) return false;
    if (el.type === "hidden") return false;
    if (el.closest("[aria-hidden='true']")) return false;
    // File inputs are often hidden behind a styled button; they still count.
    if (el.type === "file") return true;
    const box = el.getBoundingClientRect();
    return box.width > 0 && box.height > 0;
  }

  function text(node) {
    return node ? (node.textContent || "").replace(/\s+/g, " ").trim() : "";
  }

  function labelOf(el) {
    const by = el.getAttribute("aria-labelledby");
    if (by) {
      const joined = by.split(/\s+/).map((id) => text(document.getElementById(id))).join(" ").trim();
      if (joined) return joined;
    }
    if (el.type === "file") {
      const named = el.closest("[role='group'][aria-labelledby]");
      const question = named && named.getAttribute("aria-labelledby").split(/\s+/)
        .map((id) => text(document.getElementById(id))).join(" ").trim();
      if (question) return question;
    }
    if (el.id) {
      const tag = document.querySelector("label[for='" + CSS.escape(el.id) + "']");
      if (text(tag) && !F.isActionLabel(text(tag))) return text(tag);
    }
    const wrapping = el.closest("label");
    if (text(wrapping) && !F.isActionLabel(text(wrapping))) return text(wrapping);
    const group = el.closest("fieldset, .application-question, .field, [class*='question'], [class*='Field']");
    if (group) {
      const head = group.querySelector("legend, label, .application-label, [class*='label']");
      if (text(head)) return text(head);
    }
    return el.getAttribute("aria-label") || el.getAttribute("placeholder") || "";
  }

  function fieldType(el) {
    if (el.tagName === "TEXTAREA") return "textarea";
    if (el.tagName === "SELECT") return "select";
    return (el.type || "text").toLowerCase();
  }

  // One entry per question: radios of one name are one question.
  function questions() {
    const out = [];
    const radios = new Map();
    for (const el of document.querySelectorAll("input, textarea, select")) {
      if (!visible(el)) continue;
      const type = fieldType(el);
      if (["submit", "button", "reset", "image", "checkbox", "search"].includes(type)) continue;
      if (type === "radio") {
        const name = el.name || el.id;
        if (!radios.has(name)) radios.set(name, []);
        radios.get(name).push(el);
        continue;
      }
      // An upload's "required" is on the group around it, as its question is.
      const upload = type === "file" ? el.closest("[role='group'][aria-required]") : null;
      out.push({ els: [el], type, id: el.id, name: el.name, label: labelOf(el),
                 required: el.required,
                 ariaRequired: el.getAttribute("aria-required") ||
                   (upload && upload.getAttribute("aria-required")) });
    }
    for (const [name, els] of radios) {
      const group = els[0].closest("fieldset, [role='radiogroup'], .application-question, .field");
      const head = group && group.querySelector("legend, .application-label, label");
      out.push({ els, type: "radio", id: "", name, label: text(head) || labelOf(els[0]),
                 required: els.some((e) => e.required),
                 ariaRequired: group && group.getAttribute("aria-required") });
    }
    return out;
  }

  // --- setting values the way the page's own code expects ---------------------

  function native(el, prop, value) {
    const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
      : el instanceof HTMLSelectElement ? HTMLSelectElement.prototype
      : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, prop).set.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function mark(el, outline) {
    undo.push({ restore: () => { el.style.outline = el.dataset.jsaOutline || ""; } });
    if (!("jsaOutline" in el.dataset)) el.dataset.jsaOutline = el.style.outline || "";
    el.style.outline = outline;
  }

  async function attach(q, value, key) {
    if (q.els[0].files && q.els[0].files.length) return false;   // you chose one already
    const got = await ask({ type: "document", id: value.document.id });
    // A board can rebuild its form while the file is on its way (attaching the
    // resume can do it): use the field that is on the page now.
    const el = q.els[0].isConnected ? q.els[0] : document.getElementById(q.els[0].id);
    if (!el) throw new Error("the page replaced this field, so attach it yourself");
    q.els[0] = el;
    const raw = atob(got.data);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    const file = new File([bytes], value.document.filename || key + ".docx",
                          { type: got.type || "application/octet-stream" });
    const list = new DataTransfer();
    list.items.add(file);
    el.files = list.files;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    attached[key] = value.document;
    undo.push({ restore: () => { el.value = ""; attached[key] = null; } });
    return true;
  }

  function apply(q, value) {
    const el = q.els[0];
    if (value.kind === "text") {
      if (q.type === "select" || q.type === "radio") return false;   // not a free answer
      if (el.value && el.value.trim()) return false;        // never over your typing
      const before = el.value;
      native(el, "value", value.value);
      undo.push({ restore: () => native(el, "value", before) });
      return true;
    }
    if (value.kind === "yesno" && q.type === "select") {
      if (el.selectedIndex > 0) return false;
      const pick = F.chooseYesNo(Array.from(el.options, (o) => o.text), value.value);
      if (pick < 0) return false;
      const before = el.value;
      native(el, "value", el.options[pick].value);
      undo.push({ restore: () => native(el, "value", before) });
      return true;
    }
    if (value.kind === "choice" && q.type === "select") {
      if (el.selectedIndex > 0) return false;
      const pick = F.chooseOption(Array.from(el.options, (o) => o.text), value.options);
      if (pick < 0) return false;
      const before = el.value;
      native(el, "value", el.options[pick].value);
      undo.push({ restore: () => native(el, "value", before) });
      return true;
    }
    if (value.kind === "choice" && q.type === "radio") {
      if (q.els.some((r) => r.checked)) return false;
      const pick = F.chooseOption(q.els.map((r) => labelOf(r) || r.value), value.options);
      if (pick < 0) return false;
      native(q.els[pick], "checked", true);
      undo.push({ restore: () => native(q.els[pick], "checked", false) });
      return true;
    }
    if (value.kind === "yesno" && q.type === "radio") {
      if (q.els.some((r) => r.checked)) return false;
      const pick = F.chooseYesNo(q.els.map((r) => labelOf(r) || r.value), value.value);
      if (pick < 0) return false;
      native(q.els[pick], "checked", true);
      undo.push({ restore: () => native(q.els[pick], "checked", false) });
      return true;
    }
    return false;
  }

  async function fillForm() {
    data = await ask({ type: "fill" });
    if (data.state !== "ready") return { data, filled: [], missing: [], skipped: [] };
    const filled = [], missing = [], skipped = [];
    openQuestions = [];
    const found = questions();
    let recognized = 0;          // fields whose question it knew (plan competitor-gaps D5)
    for (const q of found) {
      const key = F.keyFor({ board: BOARD, id: q.id, name: q.name, label: q.label });
      if (key) recognized += 1;
      const required = F.isRequired(q);
      const name = q.label.replace(/\s*\*\s*$/, "") || q.name || q.id || "a field";
      if (key === "salary") {
        skipped.push(name + " (salary is never filled for you)");
        q.els.forEach((el) => mark(el, AMBER));
        continue;
      }
      const value = F.valueFor(key, data, q.type, q.label);
      let done = false;
      if (value && value.kind === "file" && q.type === "file") {
        try {
          done = await attach(q, value, key);
        } catch (err) {
          skipped.push(name + ": " + err.message);
        }
      } else if (key === "cover_letter" && q.type === "file") {
        skipped.push(name + " (no cover letter is drafted for this job yet)");
      } else if (value) {
        done = apply(q, value);
      }
      const first = q.els[0];
      const cap = first.maxLength > 0 ? first.maxLength : null;
      if (done) {
        filled.push({ name, source: value.source });
        q.els.forEach((el) => mark(el, GREEN));
      } else if (F.isOpenEnded({ type: q.type, label: q.label, maxlength: cap, key,
                                 empty: !String(first.value || "").trim() })) {
        // Listed under "Questions to answer", with suggestions on request.
        openQuestions.push({ el: first, label: F.questionText(q.label), maxlength: cap,
                             required });
        if (required) mark(first, AMBER);
      } else if (required) {
        missing.push(name);
        q.els.forEach((el) => mark(el, AMBER));
      }
    }
    // Nothing filled here: nothing to remember, so no "record it as applied?"
    // question on a fill that never happened.
    if (filled.length) rememberFill();
    return { data, filled, missing, skipped, seen: found.length, recognized };
  }

  // What this tab filled, for the confirmation page's question (plan 36).
  function rememberFill() {
    if (!PAGE || !data || data.state !== "ready") return;
    const docs = data.documents || {};
    const resume = attached.resume || docs.resume || null;
    const cover = attached.cover_letter || null;
    ask({ type: "fill_memory_set", entry: {
      job_id: data.job.id, page_key: PAGE, title: data.job.title, company: data.job.company,
      resume_id: resume ? resume.id : null, resume_version: resume ? resume.version : null,
      cover_id: cover ? cover.id : null, cover_version: cover ? cover.version : null,
      filled_at: Date.now() } }).catch(() => {});
  }

  function undoFill() {
    for (const step of undo.reverse()) {
      try { step.restore(); } catch (err) { /* the page removed the field */ }
    }
    undo = [];
    inserted.clear();
  }

  // --- the panel --------------------------------------------------------------

  const panelHost = document.createElement("div");
  const shadow = panelHost.attachShadow({ mode: "closed" });
  const style = document.createElement("style");
  // The dashboard's look (jsa/web/templates/base.html): its tokens, frosted
  // panel, glossy primary and quiet ghost buttons, notes and pills. Only the
  // glass is nearly opaque here: it sits on an employer's page, not on the
  // dashboard's sky, and the text has to read over whatever is underneath.
  // The theme follows the computer's setting; the dashboard's own choice
  // lives in its browser storage, which this can't read.
  style.textContent = `
    :host { all: initial;
      --ink: #0E2233; --ink-2: #2B4256; --mute: #4A6072; --rule: #CFE0EA;
      --copper: #0B7A65; --accent-text: #07654F; --surface: #fff; --surface-2: #E8F3FA;
      --sage: #2E7322; --sage-soft: #E4F4D8; --amber: #8A5110; --amber-soft: #FCEBD3;
      --pink: #FF2D55; --pink-ink: #B8133A;
      --btn: #0B7A65; --btn-top: #34B597; --btn-bottom: #08705C;
      --glass: rgba(255,255,255,.94); --glass-edge: rgba(255,255,255,.95);
      --glass-shadow: 0 10px 30px rgba(20,100,160,.22), inset 0 1px 0 rgba(255,255,255,.95); }
    @media (prefers-color-scheme: dark) {
      :host {
        --ink: #E4F3FA; --ink-2: #BDD6E3; --mute: #8FAABB; --rule: #1E3A50;
        --copper: #4FD1B5; --accent-text: #5EDCC0; --surface: #0C1E2E; --surface-2: #12293B;
        --sage: #8EDB6A; --sage-soft: #132A18; --amber: #F0B86A; --amber-soft: #33270F;
        --pink: #FF375F; --pink-ink: #FF7D96;
        --btn: #0F7A65; --btn-top: #2BB79A; --btn-bottom: #0A6553;
        --glass: rgba(12,32,50,.96); --glass-edge: rgba(120,210,255,.16);
        --glass-shadow: 0 12px 34px rgba(0,0,0,.5), inset 0 1px 0 rgba(150,225,255,.12); }
    }
    * { box-sizing: border-box; }
    .box { position: fixed; right: 16px; bottom: 16px; z-index: 2147483646;
           width: min(380px, calc(100vw - 16px)); max-height: 80vh; overflow: auto;
           overscroll-behavior: contain; scrollbar-width: thin; overflow-wrap: anywhere;
           padding: 0 16px 16px;
           font: 14px/1.5 -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
           color: var(--ink); background: var(--glass); border: 1px solid var(--glass-edge);
           border-radius: 20px; box-shadow: var(--glass-shadow);
           backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px); }
    .top { position: sticky; top: 0; z-index: 1; display: flex; align-items: center;
           justify-content: space-between; gap: 8px; margin: 0 -16px 2px; padding: 12px 12px 6px 16px;
           background: var(--surface); }
    .brand { font-size: 15px; font-weight: 700; letter-spacing: -.01em; }
    h2 { font-size: 16px; font-weight: 600; line-height: 1.3; margin: 6px 0 0; }
    p { margin: 8px 0; }
    .co { color: var(--mute); font-size: 13px; margin: 2px 0 8px; }
    .meta { color: var(--mute); font-size: 12.5px; }
    a { color: var(--accent-text); font-weight: 500; text-underline-offset: 3px; }
    ul { margin: 4px 0 0; padding-left: 16px; }
    li { margin: 2px 0; }
    li .meta { margin-left: 4px; }
    .note { border-radius: 14px; padding: 10px 12px; margin: 8px 0; font-size: 13.5px; }
    .note.good { background: var(--sage-soft); color: var(--sage); }
    /* The dashboard's system pink, as on its status pills (the ink on this
       tint measures 5.34:1 light, 6.14:1 dark). */
    .note.warn { background: color-mix(in srgb, var(--pink) 15%, var(--surface)); color: var(--pink-ink); }
    .note strong { font-weight: 600; }
    .row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
    .foot { position: sticky; bottom: -16px; display: flex; flex-wrap: wrap; gap: 8px;
            margin: 12px -16px -16px; padding: 12px 16px 16px; background: var(--surface);
            border-top: 1px solid var(--rule); }
    .foot button { flex: 1 1 auto; }
    .foot button:not(.quiet) { flex-basis: 55%; }
    button { font: inherit; font-size: 14px; font-weight: 600; min-height: 36px; padding: 8px 16px;
             border: 0; border-radius: 12px; color: #fff; cursor: pointer; background: var(--btn);
             background-image: linear-gradient(180deg, var(--btn-top) 0%, var(--btn) 35%, var(--btn-bottom) 100%);
             box-shadow: inset 0 1px 0 rgba(255,255,255,.5),
                         0 3px 10px color-mix(in srgb, var(--btn) 30%, transparent); }
    button.quiet, .question > .row button { background: var(--surface); background-image: none;
             color: var(--ink-2); border: 1px solid var(--rule); box-shadow: none; }
    button.close { flex: none; width: 32px; min-height: 32px; padding: 0; border-radius: 50%;
             font-size: 18px; font-weight: 400; line-height: 1; color: var(--mute);
             background: transparent; background-image: none; border: 0; box-shadow: none; }
    button.close:hover { background: var(--surface-2); }
    :focus-visible { outline: 2px solid var(--copper); outline-offset: 2px; }
    details { margin-top: 10px; border-top: 1px solid var(--rule); padding-top: 10px; }
    details details { border-top: 0; padding-top: 0; margin-top: 4px; }
    summary { cursor: pointer; color: var(--accent-text); font-size: 13px; font-weight: 500; }
    .glance { display: block; color: var(--mute); font-size: 12.5px; font-weight: 400; }
    details > p { font-size: 13.5px; }
    details > ul { font-size: 13.5px; color: var(--ink-2); }
    .question { margin: 12px 0 4px; }
    .question > p { margin: 0 0 4px; }
    .question > .row { margin-top: 6px; }
    .q { font-weight: 600; }
    .answer mark { background: var(--amber-soft); color: inherit; border-bottom: 2px solid var(--amber);
                   padding: 0 1px; }
    .reason { box-sizing: border-box; width: 100%; margin: 2px 0; padding: 6px 8px; font: inherit;
              color: inherit; background: var(--surface); border: 1px solid var(--mute);
              border-radius: 6px; }
    .card { padding: 10px 12px; margin: 8px 0; background: var(--surface);
            border: 1px solid var(--rule); border-radius: 14px; }
    .card p { margin: 4px 0; font-size: 13.5px; }
    .answer { white-space: pre-wrap; }
    .clamp { display: -webkit-box; -webkit-line-clamp: 5; -webkit-box-orient: vertical;
             overflow: hidden; }
    .flag { display: inline-block; font-size: 12px; font-weight: 500; padding: 1px 8px;
            border-radius: 999px; color: var(--ink-2);
            background: color-mix(in srgb, var(--ink) 6%, transparent); }
    .flag.model { background: var(--sage-soft); color: var(--sage); }
    .flag.marked { background: var(--amber-soft); color: var(--amber); }
    .flag.required { background: var(--amber-soft); color: var(--amber); font-weight: 600; }
    @media (max-width: 600px) {
      .box { left: 8px; right: 8px; bottom: 8px; width: auto; max-height: 60vh; }
      button { min-height: 44px; }
      button.close { width: 44px; }
      .card .row button { flex: 1 1 100%; }
    }
    /* In a short window the pinned bars would leave no room for the content. */
    @media (max-height: 480px) { .top, .foot { position: static; } }
    @media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
  `;
  const box = document.createElement("div");
  box.className = "box";
  box.setAttribute("role", "region");
  box.setAttribute("aria-label", "Job Search Assistant");
  shadow.append(style, box);

  function el(tag, props, children) {
    const node = document.createElement(tag);
    Object.assign(node, props || {});
    for (const child of children || []) node.append(child);
    return node;
  }

  function list(items) {
    return el("ul", {}, items.map((t) => el("li", { textContent: t })));
  }

  function button(label, action, quiet) {
    const b = el("button", { type: "button", textContent: label, className: quiet ? "quiet" : "" });
    b.addEventListener("click", action);
    return b;
  }

  // A screen's actions, pinned to the bottom of the panel: one primary, the
  // rest quiet.
  function foot(buttons) {
    return el("div", { className: "foot" }, buttons);
  }

  function heading(job) {
    return [el("h2", { textContent: job.title }), el("p", { className: "co", textContent: job.company })];
  }

  function note(kind, title, items) {
    const parts = title ? [el("strong", { textContent: title })] : [];
    if (items) parts.push(list(items));
    return el("div", { className: "note " + kind }, parts);
  }

  const closeButton = el("button", { type: "button", className: "close", textContent: "×",
                                     title: "Hide (the toolbar icon brings it back)" });
  closeButton.setAttribute("aria-label", "Hide the panel");
  closeButton.addEventListener("click", () => hidePanel());
  const panelTop = el("div", { className: "top" }, [el("span", { className: "brand", textContent: "Job Search" }),
                                                     closeButton]);

  // Some boards (Greenhouse's job-boards pages) rebuild the whole document
  // once their script loads, which throws out the panel a moment after it
  // appears. While you haven't closed it, put it back. This only re-attaches
  // the panel: it reads nothing and sends nothing.
  let panelWanted = false;
  let keeper = null;

  function keepPanel() {
    if (keeper) return;
    keeper = new MutationObserver(() => {
      if (panelWanted && !panelHost.isConnected) document.documentElement.append(panelHost);
    });
    keeper.observe(document, { childList: true, subtree: true });
  }

  function hidePanel() {
    panelWanted = false;
    panelHost.remove();
  }

  // The research section sits after a screen's content, above its actions.
  function placeAbout() {
    box.insertBefore(aboutBox, box.querySelector(":scope > .foot"));
  }

  function show(children) {
    box.replaceChildren(panelTop, ...children);
    if (aboutShown) placeAbout();
    panelWanted = true;
    if (!panelHost.isConnected) document.documentElement.append(panelHost);
    keepPanel();
    // Only once the panel is on screen: a page you never see the panel on
    // never asks, and so never has its board read.
    if (PAGE || LOCAL) loadAbout();
  }

  // --- about this company and role (plan 34) -------------------------------------
  // Read-only: what this posting asks for, the company's postings, and who
  // holds this kind of job nationwide. Collapsed until you open it. The
  // dashboard reads the company's board only when it says it should, once.

  const R = globalThis.JSAResearch;
  const aboutBox = document.createElement("details");
  aboutBox.className = "about";
  let aboutShown = false;
  let aboutAsked = false;

  function renderAbout(data, status) {
    const line = R.summary(data);
    const head = el("summary", { textContent: "About this company and role" });
    if (line) head.append(el("span", { className: "glance", textContent: line }));
    const parts = [head];
    if (status) parts.push(el("p", { className: "meta", textContent: status }));
    for (const part of R.sections(data)) {
      parts.push(el("p", {}, [el("strong", { textContent: part.heading + ": " }),
                              document.createTextNode(part.text)]));
      if (part.note) parts.push(el("p", { className: "meta", textContent: part.note }));
    }
    aboutBox.replaceChildren(...parts);
  }

  async function loadAbout() {
    if (!R || aboutAsked) return;
    aboutAsked = true;
    let data;
    try {
      data = await ask({ type: "research" });
    } catch (err) {
      return;                                  // not paired, or no dashboard: say nothing
    }
    if (!data || data.state === "unsupported") return;
    aboutShown = true;
    renderAbout(data);
    placeAbout();
    if (!R.shouldRefresh(data)) return;
    const name = data.board ? data.board.board : "the company";
    renderAbout(data, "Checking " + name + "'s job board…");
    try {
      const fresh = await ask({ type: "research_refresh" });
      if (fresh.state === "failed") {
        renderAbout(data, fresh.message || "Couldn't reach the board just now.");
      } else {
        renderAbout(fresh);
      }
    } catch (err) {
      renderAbout(data, "Couldn't reach the board just now.");   // no retry
    }
  }

  // --- the apply session (plan 31) ----------------------------------------------
  // Every step to another job is one of the buttons below; nothing on the
  // page and no timer moves the session on.

  const S = globalThis.JSASession;
  const PAGE = S ? S.pageKey(location.href) || (LOCAL ? window.__jsaTestPage || null : null)
    : null;
  let session = null;          // {state, pipeline_url} while a session runs

  function sessionJob() {
    const now = session && S.current(session.state);
    return now && S.itemKey(now) === PAGE ? now : null;
  }

  function sessionStep() {
    return "Apply session · job " + (session.state.index + 1) + " of " + session.state.items.length;
  }

  // `first` goes ahead of the session's own buttons. When it is the screen's
  // primary action (Fill), "I submitted this, next" waits as a quiet one.
  function sessionBar(first, nextIsQuiet) {
    const now = S.current(session.state);
    const n = session.state.index + 1;
    if (sessionJob()) {
      return [
        el("p", { className: "meta", textContent: sessionStep() }),
        foot([
          ...(first || []),
          button("I submitted this, next", nextAfterSubmit, nextIsQuiet),
          button("Skip, next", skipNext, true),
          button("End session", endSession, true),
        ]),
      ];
    }
    return [
      el("p", { className: "meta", textContent: sessionStep() }),
      el("p", { textContent: "You are on " + now.title + " at " + now.company + "." }),
      foot([
        button("Back to job " + n, backToCurrent),
        button("End session", endSession, true),
      ]),
    ];
  }

  function doneScreen() {
    const s = S.summary(session.state);
    const link = el("a", { href: session.pipeline_url, textContent: "Open Pipeline",
                           target: "_blank", rel: "noopener" });
    show([
      el("h2", { textContent: session.state.ended ? "Session ended" : "Session done" }),
      el("p", { textContent: s.submitted + " submitted, " + s.skipped + " skipped" +
                             (s.left ? ", " + s.left + " not reached" : "") + "." }),
      el("p", {}, [link]),
    ]);
  }

  function after(answer) {
    session = { state: answer.state,
                pipeline_url: answer.pipeline_url || (session && session.pipeline_url) };
    if (answer.done) doneScreen();
    else show([el("p", { textContent: "Opening the job…" })]);
  }

  // Recorded first (with the same confirm as outside a session), then on.
  async function nextAfterSubmit() {
    const now = sessionJob();
    if (!now) return;
    if (!data) {
      try { data = await ask({ type: "fill" }); } catch (err) { data = null; }
    }
    const docs = (data && data.state === "ready" && data.documents) || {};
    const resume = attached.resume || docs.resume || null;
    const what = resume ? " with resume v" + resume.version : " with no resume recorded";
    if (!window.confirm("Record that you submitted " + now.title + " at " + now.company +
                        what + "?\n\nOnly do this after you pressed the page's own " +
                        "Submit. The next job opens after.")) return;
    await rememberAnswers();          // before the page moves on
    const message = { type: "session_submitted", job_id: now.job_id,
                      resume: resume ? resume.id : "",
                      cover: attached.cover_letter ? attached.cover_letter.id : "" };
    try {
      let answer = await ask(message);
      if (answer.recorded && answer.recorded.needs === "confirm_unapproved") {
        if (!window.confirm("That resume is not one you approved. Record it anyway?")) return;
        answer = await ask({ ...message, confirm_unapproved: true });
      }
      if (answer.recorded && !answer.recorded.ok) {
        show([el("p", { textContent: answer.recorded.error || "Nothing recorded." }),
              ...sessionBar()]);
        return;
      }
      after(answer);
    } catch (err) {
      show([el("p", { textContent: err.message })]);
    }
  }

  async function skipNext() {
    const now = sessionJob();
    if (!now) return;
    try { after(await ask({ type: "session_skip", job_id: now.job_id })); }
    catch (err) { show([el("p", { textContent: err.message })]); }
  }

  async function backToCurrent() {
    try { after(await ask({ type: "session_back" })); }
    catch (err) { show([el("p", { textContent: err.message })]); }
  }

  async function endSession() {
    try { after(await ask({ type: "session_end" })); }
    catch (err) { show([el("p", { textContent: err.message })]); }
  }

  // --- questions to answer (plan 35) --------------------------------------------
  // The open-ended questions the fill left empty. Nothing is asked for when
  // the section appears except your earlier answers (no model). Suggest is
  // one paid model call, from its button only; an option goes into the field
  // only from its Use this button; nothing here submits.

  const SOURCE_LABEL = { model: "drafted and checked", composed: "from your own sentences",
                         yours: "your own words", marked: "drafted: check the marked parts" };
  let questionsHead = null;  // the section's summary line
  let questionsNote = null;  // what the options are, in the dashboard's words
  let left = null;           // {left_today, limit}

  function headText() {
    return "Questions to answer (" + openQuestions.length + ")" +
      (left ? " · " + left.left_today + " of " + left.limit + " suggestions left today" : "");
  }

  function card(q, option) {
    // A draft with marked sentences isn't "checked": its label says so.
    const marked = Array.isArray(option.marks) && option.marks.length > 0;
    const kind = marked ? "marked" : SOURCE_LABEL[option.source] ? option.source : "composed";
    const body = answerText(option);
    const more = button("Show all", () => {
      body.classList.toggle("clamp");
      more.textContent = body.classList.contains("clamp") ? "Show all" : "Show less";
    }, true);
    const parts = [
      el("p", {}, [el("strong", { textContent: option.angle }), document.createTextNode(" "),
                   el("span", { className: "flag " + kind, textContent: SOURCE_LABEL[kind] })]),
      body,
    ];
    if (option.note && option.note !== SOURCE_LABEL[kind]) {
      parts.push(el("p", { className: "meta", textContent: option.note }));
    }
    parts.push(el("div", { className: "row" }, [button("Use this", () => useOption(q, option)),
                                                 more]));
    return el("div", { className: "card" }, parts);
  }

  // An answer's text, with any sentence your profile doesn't back up marked.
  // Text nodes only: nothing from the dashboard is read as markup.
  function answerText(option) {
    const body = el("p", { className: "answer clamp" });
    let rest = String(option.text || "");
    const marks = Array.isArray(option.marks) ? option.marks : [];
    for (const m of marks) {
      const at = rest.indexOf(String(m.text || ""));
      if (!m.text || at < 0) continue;
      body.append(document.createTextNode(rest.slice(0, at)),
                  el("mark", { textContent: m.text,
                               title: "Not in your profile: " + (m.words || []).join(", ") }));
      rest = rest.slice(at + m.text.length);
    }
    body.append(document.createTextNode(rest));
    return body;
  }

  // The one way a suggestion reaches the page: your click on Use this.
  function useOption(q, option) {
    const field = q.el;
    if (!field.isConnected) return;
    const now = String(field.value || "");
    if (now.trim() && now !== option.text &&
        !window.confirm("Replace what's in this field with this answer?")) return;
    native(field, "value", option.text);
    undo.push({ restore: () => native(field, "value", now) });
    inserted.set(q.label, { text: option.text, source: option.source });
    mark(field, BLUE);
    q.status.textContent = "Inserted. Review it and make it sound like you before you submit.";
  }

  function showOptions(q, answer) {
    if (answer.left_today !== undefined) {
      left = { left_today: answer.left_today, limit: answer.limit };
      if (questionsHead) questionsHead.textContent = headText();
    }
    if (answer.state !== "ok") {
      q.status.textContent = answer.message || "No suggestions.";
      // Asked for a reason, your own earlier answers still come back.
      if ((answer.earlier || []).length) {
        q.box.replaceChildren(
          el("p", { className: "meta", textContent: "You answered this before:" }),
          ...answer.earlier.map((o) => card(q, o)));
      }
      return;
    }
    q.status.textContent = answer.hint ||
      "Pick one to put in the field; you can edit it there.";
    q.box.replaceChildren(...answer.options.map((o) => card(q, o)));
    if ((answer.earlier || []).length) {
      q.box.append(el("p", { className: "meta", textContent: "You answered this before:" }),
                   ...answer.earlier.map((o) => card(q, o)));
    }
  }

  async function suggestFor(q) {
    q.status.textContent = "Drafting answers…";
    try {
      showOptions(q, await ask({ type: "suggest", question: q.label, maxlength: q.maxlength,
                                 reason: q.reason ? q.reason.value : "" }));
    } catch (err) {
      q.status.textContent = err.message;
    }
  }

  async function suggestAll() {
    const n = openQuestions.length;
    const budget = left ? " of your " + left.left_today + " left today" : "";
    if (!window.confirm("Suggest answers for all " + n + " questions? This uses " + n +
                        " suggestion(s)" + budget + ", one model call each.")) return;
    for (const q of openQuestions) await suggestFor(q);
  }

  // "2026-11-04T01:52:22Z" as the reader's own date and time.
  function whenShown(at) {
    const date = new Date(String(at || ""));
    return isNaN(date) ? "earlier" : date.toLocaleString([], { month: "short", day: "numeric",
                                                             hour: "numeric", minute: "2-digit" });
  }

  async function loadEarlier() {
    let answer;
    try {
      answer = await ask({ type: "suggest_earlier",
                           questions: openQuestions.map((q) => ({ question: q.label,
                                                                  maxlength: q.maxlength })) });
    } catch (err) {
      return;
    }
    left = { left_today: answer.left_today, limit: answer.limit };
    if (questionsHead) questionsHead.textContent = headText();
    if (questionsNote && typeof answer.note === "string" && answer.note) {
      questionsNote.textContent = answer.note;
    }
    for (const q of openQuestions) {
      const hits = (answer.earlier || {})[q.label] || [];
      const last = (answer.last || {})[q.label];
      const shown = last && Array.isArray(last.options) ? last.options : [];
      if ((!hits.length && !shown.length) || q.box.childElementCount) continue;
      const parts = [];
      if (shown.length) {
        parts.push(el("p", { className: "meta", textContent: "Your last suggestions (" +
          whenShown(last.at) + "), shown again at no cost:" }), ...shown.map((o) => card(q, o)));
      }
      if (hits.length) {
        parts.push(el("p", { className: "meta", textContent: "You answered this before:" }),
                   ...hits.map((o) => card(q, o)));
      }
      q.box.replaceChildren(...parts);
    }
  }

  function questionsSection() {
    if (!openQuestions.length) return [];
    questionsHead = el("summary", { textContent: headText() });
    // The dashboard sends the current wording (plan 39); this is the fallback
    // for an older dashboard.
    questionsNote = el("p", { className: "meta", textContent: "Suggest drafts up to two " +
      "answers from your profile and the posting. Sentences your profile doesn't back up are " +
      "marked: check or remove them before you submit. Salary and demographic questions are " +
      "yours to answer." });
    const how = el("details", {}, [el("summary", { textContent: "How suggestions work" }),
                                   questionsNote]);
    const parts = [questionsHead, how];
    if (openQuestions.length > 1) {
      parts.push(el("div", { className: "row" },
                    [button("Suggest for all (" + openQuestions.length + ")", suggestAll, true)]));
    }
    for (const q of openQuestions) {
      q.status = el("p", { className: "meta" });
      q.box = el("div");
      const label = [el("span", { className: "q", textContent: q.label })];
      if (q.required) {
        label.push(document.createTextNode(" "),
                   el("span", { className: "flag required", textContent: "Required" }));
      }
      // Yours, for this answer only: sent when you press Suggest, never stored.
      q.reason = el("input", { type: "text", className: "reason", maxLength: 200,
                               placeholder: "Your own reason or point, in a line (optional)" });
      q.reason.setAttribute("aria-label", "Your own reason or point for this answer");
      parts.push(el("div", { className: "question" }, [
        el("p", {}, label),
        q.reason,
        el("div", { className: "row" }, [button("Suggest", () => suggestFor(q))]),
        q.status, q.box]));
    }
    loadEarlier();
    return [el("details", { className: "questions", open: true }, parts)];
  }

  // At "I submitted this": what you put in each question, for next time.
  // Your text is stored on your dashboard and never sent to a model.
  async function rememberAnswers() {
    for (const q of openQuestions) {
      const value = String(q.el.value || "").trim();
      if (!value) continue;
      const put = inserted.get(q.label);
      const source = put && put.text.trim() === value ? put.source : "yours";
      try {
        await ask({ type: "remember", question: q.label, body: value, source });
      } catch (err) { /* recording the application matters more */ }
    }
  }

  // --- the panel's screens ----------------------------------------------------

  function intro(message) {
    const now = session && S.current(session.state);
    const mine = sessionJob();
    if (now && !mine) {
      show(sessionBar());
      return;
    }
    const parts = [...(mine ? heading(mine) : []), el("p", { textContent: message || (mine
      ? "Fill the form, check it, press its Submit, then tell the session below."
      : "Fills this application from your tracker. You check it and press Submit yourself.") })];
    if (mine && mine.warnings.length) parts.push(note("warn", "", mine.warnings));
    const fill = hasForm() ? [button("Fill this application", run)] : [];
    if (mine) parts.push(...sessionBar(fill, fill.length > 0));
    else if (fill.length) parts.push(foot(fill));
    show(parts);
  }

  function report(result) {
    const { data: d, filled, missing, skipped } = result;
    if ((d.state === "unknown" || d.state === "not_saved") && !sessionJob()) {
      offerPrepare(d);
      return;
    }
    if (d.state !== "ready") {
      intro(d.message || "Nothing to fill here.");
      return;
    }
    const said = F.fillSummary({ seen: result.seen, recognized: result.recognized,
                                 filled: filled.length });
    const parts = [...heading(d.job), note(said.kind, said.text)];
    // What needs you comes first; what went fine folds away.
    const forYou = [...missing, ...skipped, ...(d.left_out || []).map((x) => x.note),
                    ...(d.warnings || [])];
    if (BOARD === "ashby") {
      forYou.push("Questions answered with Yes/No buttons: this never clicks anything on the page.");
    }
    if (forYou.length) parts.push(note("warn", "Needs you", forYou));
    if (!(d.documents && d.documents.resume)) {
      parts.push(el("div", { className: "note warn" }, [
        el("strong", { textContent: "No resume to attach" }),
        el("p", { className: "meta", textContent: "Drafting one is one model call" +
          (typeof d.drafts_left === "number" ? " (" + d.drafts_left + " left today)" : "") +
          ". You read it here and approve or deny it." }),
        button("Draft a resume", prepareJob)]));
    }
    parts.push(draftsSection());
    parts.push(...questionsSection());
    if (filled.length) {
      parts.push(el("details", {}, [
        el("summary", { textContent: "What was filled (" + filled.length + ")" }),
        el("ul", {}, filled.map((f) => el("li", {}, [
          document.createTextNode(f.name),
          el("span", { className: "meta", textContent: f.source })]))),
      ]));
    }
    const undoButton = button("Undo fill", () => { undoFill(); intro("Fill undone."); }, true);
    if (sessionJob()) {
      const bar = sessionBar();
      bar[bar.length - 1].append(undoButton);
      parts.push(...bar);
    } else {
      parts.push(foot([button("I submitted this", submitted), undoButton]));
    }
    show(parts);
  }

  // --- add, save and draft a resume ----------------------------------------------
  // For a job that isn't ready: one button does what the dashboard's Add,
  // Save and resume buttons do. Approving stays in the dashboard's Review,
  // where the resume can be read; this never approves or submits anything.

  function offerPrepare(d) {
    const left = typeof d.drafts_left === "number" ? " (" + d.drafts_left + " left today)" : "";
    show([
      ...(d.job ? heading(d.job) : [el("h2", { textContent: "Not in your tracker yet" })]),
      el("p", { textContent: (d.state === "unknown" ? "" : "You haven't saved this job yet. ") +
        "Add it from the job board, save it and draft a resume to read and approve in Review." }),
      el("p", { className: "meta", textContent: "Drafting is one model call" + left + "." }),
      foot([button("Add, save and draft a resume", prepareJob)]),
    ]);
  }

  async function prepareJob() {
    show([el("p", { textContent: "Drafting a resume. This can take up to a minute…" })]);
    try {
      const answer = await ask({ type: "prepare", confirm: "draft" });
      const parts = [el("p", { textContent: answer.message || "Nothing was done." })];
      if (answer.state === "drafted" || answer.state === "exists") {
        parts.push(draftsSection());
        if (answer.review_url) {
          parts.push(el("p", {}, [el("a", { href: answer.review_url, textContent: "Open Review",
                                            target: "_blank", rel: "noopener" })]));
        }
      }
      parts.push(foot([button("Fill this application", run)]));
      show(parts);
    } catch (err) {
      show([el("p", { textContent: err.message })]);
    }
  }

  // --- read a draft, then approve or deny it (2026-11-04) -------------------------
  // The draft's own text and what the check flagged, shown here so you can
  // read it before deciding. A decision is only ever your Approve or Deny
  // press, after a confirm; it is the same decision Review records.

  const KIND_LABEL = { resume: "Resume", cover_letter: "Cover letter" };

  function draftsSection() {
    const holder = el("div", { className: "drafts" });
    loadDrafts(holder);
    return holder;
  }

  async function loadDrafts(holder) {
    let answer;
    try {
      answer = await ask({ type: "review" });
    } catch (err) {
      holder.replaceChildren(el("p", { className: "meta", textContent: err.message }));
      return;
    }
    const waiting = (answer && answer.waiting) || [];
    holder.replaceChildren(...waiting.map((w) => draftCard(w, holder)));
  }

  function draftCard(w, holder) {
    const label = (KIND_LABEL[w.kind] || "Draft") + " v" + w.version;
    const reasonBox = el("input", { type: "text", maxLength: 300, className: "reason",
                                    placeholder: "Why deny it? (optional, helps the next draft)" });
    reasonBox.setAttribute("aria-label", "Why deny " + label);
    const parts = [el("strong", { textContent: label + " is waiting for you" })];
    if (w.flags.length) parts.push(note("warn", "The check flagged", w.flags));
    parts.push(el("details", {}, [
      el("summary", { textContent: "Read it (" + w.paragraphs.length + " lines)" }),
      ...w.paragraphs.map((t) => el("p", { textContent: t }))]));
    parts.push(reasonBox);
    parts.push(el("div", { className: "row" }, [
      button("Approve", () => approveDraft(w, label, holder)),
      button("Deny", () => denyDraft(w, label, reasonBox, holder), true)]));
    return el("div", { className: "note" }, parts);
  }

  async function approveDraft(w, label, holder) {
    if (!window.confirm("Approve " + label + "? Approve it only if you have read it and " +
                        "it says nothing that isn't true of you.")) return;
    let answer;
    try {
      answer = await ask({ type: "decide", approval_id: w.approval_id,
                           decision: "approve", confirm: "decide" });
    } catch (err) {
      answer = { ok: false, error: err.message };
    }
    await decided(holder, label, answer);
  }

  async function denyDraft(w, label, reasonBox, holder) {
    if (!window.confirm("Deny " + label + "? You can draft a new one afterwards.")) return;
    let answer;
    try {
      answer = await ask({ type: "decide", approval_id: w.approval_id,
                           decision: "reject", confirm: "decide", feedback: reasonBox.value });
    } catch (err) {
      answer = { ok: false, error: err.message };
    }
    await decided(holder, label, answer);
  }

  async function decided(holder, label, answer) {
    const denied = answer && answer.ok && answer.decision !== "approve";
    const said = answer && answer.ok
      ? label + (denied
        ? " denied. Remove it from the form if it was attached, then draft a new one."
        : " approved. If the form has an older file attached, press Undo fill, then " +
          "Fill this application again.")
      : (answer && answer.error) || "Nothing decided.";
    await loadDrafts(holder);
    holder.prepend(el("p", { className: "meta", textContent: said }));
    if (denied && label.startsWith("Resume")) holder.append(button("Draft a resume", prepareJob));
  }

  let lastReport = null;

  async function run() {
    show([el("p", { textContent: "Filling from your tracker…" })]);
    try {
      lastReport = await fillForm();
      report(lastReport);
      watchForConfirmation();
    } catch (err) {
      intro(err.message);
    }
  }

  // --- "Record it as applied?" (plan 36) -----------------------------------------
  // When the board shows its own "application received" page, the panel asks.
  // Watching the page only ever shows the question; recording is your click
  // on Record as applied, the same record "I submitted this" makes.

  let promptShown = false;
  let watching = false;
  let pending = null;          // the remembered fill the question is about

  function pageFacts() {
    const heads = Array.from(document.querySelectorAll("h1, h2, h3, [role='alert'], [role='status']"),
                             (n) => text(n).slice(0, 200)).slice(0, 30);
    return { host: location.hostname, path: location.pathname, headings: heads,
             formPresent: hasForm() };
  }

  // Ashby swaps the form for its thank-you text in place.
  function watchForConfirmation() {
    if (watching) return;
    watching = true;
    const watch = new MutationObserver(() => {
      if (F.looksSubmitted(pageFacts())) {
        watch.disconnect();
        offerRecord();
      }
    });
    watch.observe(document.documentElement, { childList: true, subtree: true,
                                              characterData: true });
  }

  async function offerRecord() {
    if (promptShown || !PAGE) return;
    promptShown = true;
    let memory = null;
    try {
      memory = F.rememberedFor(await ask({ type: "fill_memory_get" }), PAGE, Date.now());
    } catch (err) {
      memory = null;
    }
    if (!memory) {                           // nothing filled here lately: nothing to ask
      if (session && S.current(session.state)) intro();
      return;
    }
    let state = null;
    try { state = await ask({ type: "fill" }); } catch (err) { state = null; }
    const head = heading(memory);
    if (state && state.state === "past") {
      show([...head, el("p", { textContent: state.status === "applied" && state.applied_at
        ? "Already recorded as applied on " + state.applied_at.slice(0, 10) + "."
        : state.message || "Already recorded." }),
            ...(sessionJob() ? sessionBar() : [])]);
      return;
    }
    pending = memory;
    const docs = memory.resume_version
      ? "resume v" + memory.resume_version +
        (memory.cover_version ? " and cover letter v" + memory.cover_version : "")
      : "no resume recorded";
    const row = sessionJob()
      ? [button("Record as applied, next", nextAfterSubmit), button("Not yet", notYet, true)]
      : [button("Record as applied", recordFromPrompt), button("Not yet", notYet, true)];
    show([...head,
          el("p", { textContent: "Looks like your application went through. Record it as " +
                                 "applied, with " + docs + "?" }),
          foot(row)]);
  }

  async function recordFromPrompt() {
    const m = pending;
    if (!m) return;
    await rememberAnswers();
    const message = { type: "applied", job_id: m.job_id, confirm: "submitted",
                      how: "confirmation_prompt", resume: m.resume_id || "",
                      cover: m.cover_id || "" };
    try {
      let answer = await ask(message);
      if (answer.needs === "confirm_unapproved") {
        if (!window.confirm("That resume is not one you approved. Record it anyway?")) return;
        answer = await ask({ ...message, confirm_unapproved: true });
      }
      pending = null;
      show([el("p", { textContent: answer.ok ? "Recorded. It's in your Pipeline as applied."
                                             : answer.error || "Nothing recorded." })]);
    } catch (err) {
      show([el("p", { textContent: err.message })]);
    }
  }

  function notYet() {
    pending = null;
    if (lastReport) report(lastReport);
    else hidePanel();
  }

  // Recorded only after you say so, twice if the resume isn't approved.
  async function submitted() {
    if (!data || data.state !== "ready") return;
    const resume = attached.resume || (data.documents || {}).resume;
    const what = resume ? " with resume v" + resume.version : " with no resume recorded";
    if (!window.confirm("Record that you submitted " + data.job.title + " at " +
                        data.job.company + what + "?\n\nOnly do this after you pressed " +
                        "the page's own Submit.")) return;
    await rememberAnswers();
    const message = { type: "applied", job_id: data.job.id, confirm: "submitted",
                      resume: resume ? resume.id : "",
                      cover: attached.cover_letter ? attached.cover_letter.id : "" };
    try {
      let answer = await ask(message);
      if (answer.needs === "confirm_unapproved") {
        if (!window.confirm("That resume is not one you approved. Record it anyway?")) return;
        answer = await ask({ ...message, confirm_unapproved: true });
      }
      show([el("p", { textContent: answer.ok ? answer.message : answer.error })]);
    } catch (err) {
      show([el("p", { textContent: err.message })]);
    }
  }

  // --- starting up ------------------------------------------------------------

  // Application forms render late; show the panel once one appears (or, on a
  // session's job, refresh it so the Fill button appears).
  function hasForm() {
    return Boolean(document.querySelector("input[type='file'], input[type='email'], " +
                                          "input[name*='email' i], input[id*='email' i]"));
  }

  function whenFormAppears(then) {
    if (hasForm()) { then(); return; }
    const watch = new MutationObserver(() => {
      if (hasForm()) { watch.disconnect(); then(); }
    });
    watch.observe(document.documentElement, { childList: true, subtree: true });
    setTimeout(() => watch.disconnect(), 20000);
  }

  async function begin() {
    const asked = location.hash === "#jsa-apply-session";
    // A board's own "application received" page (Lever's /thanks,
    // Greenhouse's /confirmation): ask about the fill this tab remembers.
    const received = !hasForm() && F.looksSubmitted(pageFacts());
    if (S) {
      try {
        session = await ask({ type: "session_get" });
        if ((!session.state || session.state.done) && asked) {
          session = await ask({ type: "session_start" });
          if (session.state.done) { doneScreen(); return; }     // nothing ready
        }
        if (!session.state || session.state.done) session = null;
      } catch (err) {
        session = null;
        if (asked) { intro(err.message); return; }
      }
    }
    if (received) { offerRecord(); return; }
    if (session && sessionJob()) {
      intro();
      if (!hasForm()) whenFormAppears(intro);
      return;
    }
    if (session && PAGE) { intro(); return; }   // a job page, but not the session's
    whenFormAppears(intro);
  }

  // The toolbar icon (background.js) asks for the panel again, after it was
  // hidden or never appeared. It only shows the panel.
  function showAgain(message) {
    if (!message || message.type !== "show_panel") return;
    if (hasForm()) intro();
    else if (window.top === window) {
      intro("No application form on this page yet. Open the application, then " +
            "press the toolbar icon again.");
    }
  }
  if (globalThis.chrome && chrome.runtime && chrome.runtime.onMessage) {
    chrome.runtime.onMessage.addListener(showAgain);
  }

  begin();
})();
