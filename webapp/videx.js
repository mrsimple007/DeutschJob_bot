/* VIDEX mini app. All form logic lives on the server; this page shows the state it returns and sends edits.
   Data from the server is always inserted as text (textContent), never as HTML. */
"use strict";

const tg = window.Telegram && window.Telegram.WebApp;
const params = new URLSearchParams(location.search);
const PID = params.get("pid") || "";
const $app = document.getElementById("app");

const T = {
  en: {
    open_from_bot: "Open this page from the bot: /videx → 📱 Open VIDEX app.",
    choose_visa: "Choose the visa type", saved: "Saved answers: {n}",
    upload_title: "1. Upload your documents",
    upload_text: "Passport data page (with the two code lines at the bottom), school or employer letter, "
      + "and anything else you have. Photos or PDF.",
    pick_files: "📎 Choose photos or PDF files", drop_here: "Drop files here or tap to choose",
    drop_types: "Photos or PDF · up to 8 files, 10 MB each", files_n: "{n} of {max} files", remove: "Remove",
    data_title: "Saved data", data_text: "Your answers are stored encrypted for this profile so you don't have to "
      + "type them again. Delete them here at any time.",
    delete_saved: "🗑 Delete saved answers", confirm_delete: "Delete all saved VIDEX answers of this profile? This cannot be undone.",
    deleted: "Saved answers deleted.",
    notes_ph: "Notes in any language: birth place, marital status, "
      + "parents (names, birth dates, places), home address, phone, email, school, course dates, address in Germany…",
    analyse: "🧠 Read with AI", analysing: "Reading your documents… this can take up to a minute.",
    privacy: "The files go to Google's Gemini AI for reading and are not stored by the bot.",
    result: "🤖 Filled {f} answers. {u} need a check, {i} were not valid. Fields marked 🤖 came from the AI: compare them with your documents.",
    review_title: "2. Check and complete the answers", only_missing: "Show only what's missing",
    left: "{n} left", all_done: "All answers complete",
    use: "Use", ai_sug: "🤖 AI suggestion: {v}", ai_bad: "🤖 The AI read “{v}”, but: {why}",
    ai_mark: "🤖 from the AI, please check", decl: "You always answer this yourself.",
    skip: "Not applicable", clear: "Clear", choose: "Choose…", country_ph: "Type a country",
    create: "Create PDF", n_left: "{n} answers left", confirm_fill: "Create the VIDEX PDF now? It arrives in the chat in about a minute.",
    filling: "✅ Started. The PDF arrives in the chat in about a minute. You can close this window.",
    close: "Close", saving_failed: "Could not save. Check your connection and try again.",
    err_busy: "Already working on it. Please wait.", err_quota: "Daily limit for AI reading reached. Try again tomorrow.",
    err_ai_busy: "Google's AI is overloaded right now. Try again in a few minutes.",
    err_ai_failed: "The AI could not read this. Try clearer photos, or fill the fields by hand.",
    err_type: "Only photos (JPG, PNG, WEBP, HEIC) and PDF files.", err_size: "A file is too large (max 10 MB).",
    err_total: "Files are too large together (max 40 MB).", err_count: "Max 8 files.",
    err_empty: "Add a file or some notes first.", err_auth: "Session expired. Close and open the app again from the bot.",
    err_videx: "videx.diplo.de is not reachable right now. Try again later.", err_generic: "Something went wrong. Try again.",
    err_incomplete: "Some answers are still missing.",
  },
  uz: {
    open_from_bot: "Bu sahifani botdan oching: /videx → 📱 Open VIDEX app.",
    choose_visa: "Viza turini tanlang", saved: "Saqlangan javoblar: {n}",
    upload_title: "1. Hujjatlaringizni yuklang",
    upload_text: "Pasportning ma’lumotlar sahifasi (pastidagi ikki qator kod bilan), maktab yoki ish beruvchi xati "
      + "va boshqa hujjatlar. Rasm yoki PDF.",
    pick_files: "📎 Rasm yoki PDF fayllarni tanlang", drop_here: "Fayllarni shu yerga tashlang yoki tanlash uchun bosing",
    drop_types: "Rasm yoki PDF · 8 tagacha fayl, har biri 10 MB gacha", files_n: "{n} / {max} fayl", remove: "O‘chirish",
    data_title: "Saqlangan ma’lumotlar", data_text: "Javoblaringiz qayta yozmasligingiz uchun shu profil uchun "
      + "shifrlangan holda saqlanadi. Ularni istalgan vaqtda shu yerda o‘chirishingiz mumkin.",
    delete_saved: "🗑 Saqlangan javoblarni o‘chirish", confirm_delete: "Shu profilning barcha saqlangan VIDEX javoblari o‘chirilsinmi? Buni qaytarib bo‘lmaydi.",
    deleted: "Saqlangan javoblar o‘chirildi.",
    notes_ph: "Istalgan tilda izoh: tug‘ilgan joy, oilaviy holat, "
      + "ota-ona (ism, tug‘ilgan sana va joy), uy manzili, telefon, email, maktab, kurs sanalari, Germaniyadagi manzil…",
    analyse: "🧠 AI bilan o‘qish", analysing: "Hujjatlaringiz o‘qilmoqda… bu bir daqiqagacha davom etishi mumkin.",
    privacy: "Fayllar o‘qish uchun Google Gemini AI ga yuboriladi va bot ularni saqlamaydi.",
    result: "🤖 {f} ta javob to‘ldirildi. {u} tasini tekshirish kerak, {i} tasi noto‘g‘ri. 🤖 belgili maydonlarni hujjatlaringiz bilan solishtiring.",
    review_title: "2. Javoblarni tekshiring va to‘ldiring", only_missing: "Faqat yetishmayotganlarni ko‘rsatish",
    left: "{n} ta qoldi", all_done: "Barcha javoblar to‘liq",
    use: "Tanlash", ai_sug: "🤖 AI taklifi: {v}", ai_bad: "🤖 AI “{v}” deb o‘qidi, lekin: {why}",
    ai_mark: "🤖 AI to‘ldirdi, tekshiring", decl: "Bunga har doim o‘zingiz javob berasiz.",
    skip: "Taalluqli emas", clear: "Tozalash", choose: "Tanlang…", country_ph: "Davlat nomini yozing",
    create: "PDF yaratish", n_left: "{n} ta javob qoldi", confirm_fill: "VIDEX PDF hozir yaratilsinmi? U taxminan bir daqiqada chatga keladi.",
    filling: "✅ Boshlandi. PDF taxminan bir daqiqada chatga keladi. Bu oynani yopishingiz mumkin.",
    close: "Yopish", saving_failed: "Saqlab bo‘lmadi. Internetni tekshirib, qayta urinib ko‘ring.",
    err_busy: "Allaqachon bajarilmoqda. Kuting.", err_quota: "AI o‘qishning kunlik limiti tugadi. Ertaga urinib ko‘ring.",
    err_ai_busy: "Google AI hozir band. Bir necha daqiqadan so‘ng urinib ko‘ring.",
    err_ai_failed: "AI buni o‘qiy olmadi. Aniqroq rasm yuboring yoki maydonlarni qo‘lda to‘ldiring.",
    err_type: "Faqat rasm (JPG, PNG, WEBP, HEIC) va PDF fayllar.", err_size: "Fayl juda katta (ko‘pi bilan 10 MB).",
    err_total: "Fayllar birgalikda juda katta (ko‘pi bilan 40 MB).", err_count: "Ko‘pi bilan 8 ta fayl.",
    err_empty: "Avval fayl yoki izoh qo‘shing.", err_auth: "Sessiya tugadi. Ilovani yopib, botdan qayta oching.",
    err_videx: "videx.diplo.de hozir ishlamayapti. Keyinroq urinib ko‘ring.", err_generic: "Xatolik yuz berdi. Qayta urinib ko‘ring.",
    err_incomplete: "Ba’zi javoblar hali yetishmayapti.",
  },
};
let lang = "en";
const t = (k, v = {}) => ((T[lang] && T[lang][k]) || T.en[k] || k).replace(/\{(\w+)\}/g, (_, x) => String(v[x] ?? ""));

const st = { visa: null, state: null, countries: [], byName: new Map(), files: [], onlyMissing: false,
             errors: {}, drafts: {}, result: null, done: false };

/* ---------------------------------------------------------------- helpers */
function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v === true) n.setAttribute(k, "");
    else n.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) n.append(c);
  return n;
}
function haptic(kind) { try { tg.HapticFeedback.notificationOccurred(kind); } catch (e) { /* not in Telegram */ } }
function alertMsg(text) { if (tg && tg.showAlert) tg.showAlert(text); else alert(text); }
function overlay(text) {
  document.getElementById("overlay-text").textContent = text || "";
  document.getElementById("overlay").hidden = !text;
}
const ERR = { busy: "err_busy", quota: "err_quota", ai_busy: "err_ai_busy", ai_failed: "err_ai_failed", type: "err_type",
  size: "err_size", total: "err_total", count: "err_count", empty: "err_empty", auth: "err_auth",
  videx_unreachable: "err_videx", incomplete: "err_incomplete" };

async function api(path, opts = {}) {
  const q = new URLSearchParams({ pid: PID });
  if (st.visa) q.set("visa", st.visa);
  const headers = Object.assign({ "X-Telegram-Init-Data": tg ? tg.initData : "" }, opts.headers || {});
  let r;
  try {
    r = await fetch(`api/${path}?${q}`, Object.assign({}, opts, { headers }));
  } catch (e) {
    throw new Error(t("saving_failed"));
  }
  let body = {};
  try { body = await r.json(); } catch (e) { /* empty */ }
  if (!r.ok) throw new Error(t(ERR[body.error] || "err_generic"));
  return body;
}
const postJSON = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" },
                                             body: JSON.stringify(Object.assign({ visa: st.visa }, data)) });

/* ---------------------------------------------------------------- start */
async function start() {
  if (!tg || !tg.initData) { $app.replaceChildren(el("p", { class: "card center", text: T.en.open_from_bot })); return; }
  tg.ready(); tg.expand();
  try {
    const init = await api("init");
    lang = init.ui === "uz" ? "uz" : "en";
    document.documentElement.lang = lang;
    const last = (() => { try { return localStorage.getItem(`videx-visa-${PID}`); } catch (e) { return null; } })();
    const known = init.visas.map(v => v[0]);
    if (known.length === 1 || known.includes(last)) return openVisa(known.includes(last) ? last : known[0]);
    $app.replaceChildren(el("div", { class: "card" },
      el("h1", { text: "🛂 VIDEX" }), el("p", { class: "muted", text: `${init.profile} · ${t("saved", { n: init.saved })}` }),
      el("h2", { text: t("choose_visa") }),
      init.visas.map(([k, label]) => el("button", { class: "choice", text: label, onclick: () => openVisa(k) }))));
  } catch (e) { $app.replaceChildren(el("p", { class: "card center", text: e.message })); }
}

async function openVisa(visa) {
  st.visa = visa;
  try { localStorage.setItem(`videx-visa-${PID}`, visa); } catch (e) { /* private mode */ }
  try {
    const s = await api("state");
    st.countries = s.countries || [];
    st.byName = new Map(st.countries.map(([k, n]) => [n.toLowerCase(), k]));
    setState(s, true);
  } catch (e) { $app.replaceChildren(el("p", { class: "card center", text: e.message })); }
}

/* ---------------------------------------------------------------- rendering */
const keysOf = s => s.sections.flatMap(x => x.questions.map(q => q.key)).join(",");

function setState(s, full, key) {
  const before = st.state ? keysOf(st.state) : "";
  st.state = s;
  if (full || keysOf(s) !== before) render();      // questions appeared or disappeared: redraw, keep focus
  else if (key) {                                   // only the saved question changes; focus elsewhere stays
    const q = s.sections.flatMap(x => x.questions).find(x => x.key === key);
    const old = document.getElementById(`q-${key}`);
    if (q && old) old.replaceWith(renderQuestion(q));
  }
  updateHeader();
  updateMainButton();
}

function updateHeader() {
  const s = st.state;
  const bar = document.getElementById("bar");
  if (bar) bar.style.width = `${s.total ? Math.round(100 * s.done / s.total) : 0}%`;
  const p = document.getElementById("progress");
  if (p) p.textContent = s.done === s.total ? t("all_done") : `${s.done}/${s.total} · ${t("left", { n: s.total - s.done })}`;
  const who = document.getElementById("who");
  if (who) who.textContent = `${s.visa_label} · 👤 ${s.applicant}`;
  for (const sec of s.sections) {
    const c = document.getElementById(`cnt-${sec.name}`);
    if (!c) continue;
    const left = sec.questions.filter(q => !q.answered).length;
    c.textContent = left ? t("left", { n: left }) : "✓";
    c.className = "count" + (left ? " left" : "");
  }
}

function render() {
  const s = st.state;
  const focused = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.key : null;
  const header = el("div", { class: "card" },
    el("h1", { text: "🛂 VIDEX" }), el("div", { id: "who", class: "muted small" }),
    el("div", { class: "bar" }, el("div", { id: "bar" })), el("div", { id: "progress", class: "small" }));
  const sections = s.sections.map(sec => {
    const qs = sec.questions.filter(q => !st.onlyMissing || !q.answered || q.ai || st.errors[q.key]);
    if (!qs.length) return null;
    const left = sec.questions.filter(q => !q.answered).length;
    return el("details", { class: "sec", open: left > 0 || st.onlyMissing },
      el("summary", {}, el("span", { text: sec.name }), el("span", { id: `cnt-${sec.name}`, class: "count" })),
      qs.map(renderQuestion));
  });
  $app.replaceChildren(header, renderUpload(),
    el("h2", { class: "review", text: t("review_title") }),
    el("label", { class: "filter" },
      el("input", { type: "checkbox", checked: st.onlyMissing, onchange: e => { st.onlyMissing = e.target.checked; render(); } }),
      t("only_missing")),
    sections, renderDanger());
  if (focused) { const f = document.querySelector(`[data-key="${CSS.escape(focused)}"]`); if (f) f.focus(); }
}

/* ---------------------------------------------------------------- files: drop or pick, shown as a list of names */
const MAX_FILES = 8, MAX_MB = 10, MAX_TOTAL_MB = 40;
const OK_TYPES = ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif", "application/pdf"];
const OK_EXT = /\.(jpe?g|png|webp|heic|heif|pdf)$/i;
const fmtSize = n => n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;

function addFiles(list) {
  const problems = new Set();
  for (const f of list) {
    if (!(OK_TYPES.includes((f.type || "").toLowerCase()) || OK_EXT.test(f.name))) { problems.add(t("err_type")); continue; }
    if (f.size > MAX_MB * 1048576) { problems.add(t("err_size")); continue; }
    if (st.files.some(x => x.name === f.name && x.size === f.size)) continue;           // same file twice
    if (st.files.length >= MAX_FILES) { problems.add(t("err_count")); break; }
    if (st.files.reduce((s, x) => s + x.size, 0) + f.size > MAX_TOTAL_MB * 1048576) { problems.add(t("err_total")); break; }
    st.files.push(f);
  }
  renderFiles();
  if (problems.size) { haptic("error"); alertMsg([...problems].join("\n")); }
}

function renderFiles() {
  const ul = document.getElementById("files");
  if (!ul) return;
  ul.replaceChildren(...st.files.map((f, i) =>
    el("li", {},
      el("span", { class: "fname", text: `${/pdf$/i.test(f.type) || /\.pdf$/i.test(f.name) ? "📄" : "🖼"} ${f.name}` }),
      el("span", { class: "fsize", text: fmtSize(f.size) }),
      el("button", { class: "link", text: "✕", "aria-label": t("remove"),
                     onclick: () => { st.files.splice(i, 1); renderFiles(); } }))));
  const c = document.getElementById("files-count");
  if (c) c.textContent = st.files.length ? t("files_n", { n: st.files.length, max: MAX_FILES }) : "";
}

function renderUpload() {
  const input = el("input", { type: "file", multiple: true, accept: "image/*,application/pdf",
    onchange: e => { addFiles(e.target.files); e.target.value = ""; } });
  const zone = el("label", { class: "drop" }, input,
    el("div", { class: "drop-icon", text: "📥" }), el("div", { text: t("drop_here") }),
    el("div", { class: "small muted", text: t("drop_types") }));
  let depth = 0;                                      // dragenter/leave fire for child elements too
  zone.addEventListener("dragenter", e => { e.preventDefault(); depth++; zone.classList.add("over"); });
  zone.addEventListener("dragover", e => { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; });
  zone.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; zone.classList.remove("over"); } });
  zone.addEventListener("drop", e => { e.preventDefault(); e.stopPropagation(); depth = 0; zone.classList.remove("over"); addFiles(e.dataTransfer.files); });
  const notes = el("textarea", { id: "notes", placeholder: t("notes_ph"), maxlength: "30000" });
  notes.value = st.notes || "";
  notes.addEventListener("input", () => { st.notes = notes.value; });
  const res = st.result ? el("div", { class: "banner", text: t("result", st.result) }) : null;
  const card = el("div", { class: "card" },
    el("h2", { text: t("upload_title") }), el("p", { class: "muted small", text: t("upload_text") }),
    zone, el("div", { id: "files-count", class: "small muted mt" }), el("ul", { id: "files", class: "files" }), notes,
    el("button", { class: "full mt", text: t("analyse"), onclick: analyse }),
    el("p", { class: "muted small", text: t("privacy") }), res);
  setTimeout(renderFiles, 0);
  return card;
}

function renderDanger() {
  return el("div", { class: "card" },
    el("h2", { text: t("data_title") }), el("p", { class: "muted small", text: t("data_text") }),
    el("button", { class: "danger full", text: t("delete_saved"), onclick: forget }));
}

async function forget() {
  const go = await new Promise(res => (tg.showConfirm ? tg.showConfirm(t("confirm_delete"), res) : res(confirm(t("confirm_delete")))));
  if (!go) return;
  try {
    await postJSON("forget", {});
    haptic("success");
    Object.assign(st, { result: null, errors: {}, drafts: {}, files: [], notes: "" });
    alertMsg(t("deleted"));
    await openVisa(st.visa);
  } catch (e) { alertMsg(e.message); }
}

/* a file dropped outside the zone must not make the webview open it */
window.addEventListener("dragover", e => e.preventDefault());
window.addEventListener("drop", e => { e.preventDefault(); if (e.dataTransfer && e.dataTransfer.files.length) addFiles(e.dataTransfer.files); });

function renderQuestion(q) {
  const missing = !q.answered;
  const state = q.answered ? (q.ai ? "🤖" : "✓") : "•";
  const box = el("div", { id: `q-${q.key}`, class: "q" + (missing ? " missing" : "") },
    el("label", { for: `in-${q.key}` }, el("span", { class: "state", text: state }), q.label));
  if (q.hint) box.append(el("div", { class: "hint", text: q.hint }));
  box.append(control(q));
  if (q.ai) box.append(el("div", { class: "ai", text: t("ai_mark") }));
  if (q.suggest) box.append(el("div", { class: "ai" }, t("ai_sug", { v: q.suggest[1] }), " ",
    el("button", { class: "link", text: t("use"), onclick: () => save(q.key, q.suggest[0]) })));
  if (q.bad) box.append(el("div", { class: "ai", text: t("ai_bad", { v: q.bad[0], why: q.bad[1] }) }));
  if (q.never_ai) box.append(el("div", { class: "decl", text: t("decl") }));
  if (st.errors[q.key]) box.append(el("div", { class: "err", text: st.errors[q.key] }));
  if (q.opt && q.value !== "") box.append(el("button", { class: "link", text: t("skip"), onclick: () => save(q.key, "") }));
  return box;
}

function control(q) {
  const id = `in-${q.key}`;
  if (q.options) {
    if (q.options.length <= 4) {
      return el("div", { class: "seg", role: "group" }, q.options.map(([k, lab]) =>
        el("button", { class: q.value === k ? "on" : "", text: lab, "data-key": q.key, onclick: () => save(q.key, k) })));
    }
    const sel = el("select", { id, "data-key": q.key, onchange: e => save(q.key, e.target.value || null) },
      el("option", { value: "", text: t("choose") }),
      q.options.map(([k, lab]) => el("option", { value: k, text: lab, selected: q.value === k })));
    return sel;
  }
  if (q.kind === "country") {
    const name = q.answered ? q.shown : "";
    const inp = el("input", { id, "data-key": q.key, list: "countries", placeholder: t("country_ph"), autocomplete: "off" });
    inp.value = st.errors[q.key] && st.drafts[q.key] != null ? st.drafts[q.key] : (name === "—" ? "" : name);
    inp.addEventListener("change", () => {
      const v = inp.value.trim();
      save(q.key, v ? (st.byName.get(v.toLowerCase()) || v) : null);
    });
    ensureCountries();
    return inp;
  }
  const type = q.kind === "email" ? "email" : q.kind === "phone" ? "tel" : "text";
  const inp = el("input", { id, type, "data-key": q.key, autocomplete: "off",
    inputmode: q.kind === "date" ? "numeric" : undefined,
    placeholder: q.kind === "date" ? "DD.MM.YYYY" : q.kind === "phone" ? "+998 90 123 45 67" : "" });
  inp.value = st.errors[q.key] && st.drafts[q.key] != null ? st.drafts[q.key] : (q.value || "");   // keep a rejected entry
  inp.addEventListener("change", () => save(q.key, inp.value.trim() === "" ? null : inp.value));
  return inp;
}

function ensureCountries() {
  if (document.getElementById("countries")) return;
  document.body.append(el("datalist", { id: "countries" }, st.countries.map(([k, n]) => el("option", { value: n }))));
}

/* ---------------------------------------------------------------- actions */
let saving = Promise.resolve();
function save(key, value) {
  st.drafts[key] = value;
  saving = saving.then(async () => {           // one save at a time, in order
    try {
      const s = await postJSON("answer", { key, value });
      if (s.error) { st.errors[key] = s.error; haptic("error"); } else { delete st.errors[key]; delete st.drafts[key]; }
      setState(s, false, key);
    } catch (e) { alertMsg(e.message); }
  });
  return saving;
}

async function analyse() {
  const notes = (st.notes || "").trim();
  if (!st.files.length && !notes) return alertMsg(t("err_empty"));
  const fd = new FormData();
  fd.append("visa", st.visa);
  fd.append("notes", notes);
  for (const f of st.files) {                        // some phones send HEIC/PDF without a type: set it from the name
    const ext = (f.name.match(/\.(\w+)$/) || [])[1] || "";
    const type = f.type || { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp",
                             heic: "image/heic", heif: "image/heif", pdf: "application/pdf" }[ext.toLowerCase()] || "";
    fd.append("file", type === f.type ? f : new Blob([f], { type }), f.name);
  }
  overlay(t("analysing"));
  try {
    const s = await api("analyse", { method: "POST", body: fd });
    st.result = { f: s.result.filled, u: s.result.unsure, i: s.result.invalid };
    st.files = []; st.notes = "";
    haptic("success");
    setState(s, true);
  } catch (e) { haptic("error"); alertMsg(e.message); }
  finally { overlay(""); }
}

function updateMainButton() {
  if (!tg || !tg.MainButton || st.done) return;
  const s = st.state, left = s.total - s.done;
  tg.MainButton.setText(left ? t("n_left", { n: left }) : t("create"));
  tg.MainButton.show();
}

function firstMissing() {
  for (const sec of st.state.sections) for (const q of sec.questions) if (!q.answered) return q.key;
  return null;
}

async function onMain() {
  const key = firstMissing();
  if (key) {
    const node = document.getElementById(`q-${key}`);
    if (node) {
      const d = node.closest("details"); if (d) d.open = true;
      node.scrollIntoView({ behavior: "smooth", block: "center" });
      const f = node.querySelector("input,select,button"); if (f) setTimeout(() => f.focus(), 300);
    }
    return;
  }
  const go = await new Promise(res => (tg.showConfirm ? tg.showConfirm(t("confirm_fill"), res) : res(confirm(t("confirm_fill")))));
  if (!go) return;
  try {
    tg.MainButton.showProgress();
    await postJSON("fill", {});
    st.done = true;
    tg.MainButton.hideProgress(); tg.MainButton.hide();
    haptic("success");
    $app.replaceChildren(el("div", { class: "card center" }, el("p", { text: t("filling") }),
      el("button", { text: t("close"), onclick: () => tg.close() })));
  } catch (e) { tg.MainButton.hideProgress(); alertMsg(e.message); }
}

if (tg && tg.MainButton) tg.MainButton.onClick(onMain);
start();
