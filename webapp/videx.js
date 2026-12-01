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
    upload_title: "1. Add your documents",
    upload_text: "Passport data page (with the two code lines at the bottom), school or employer letter, and anything "
      + "else you have. Photos or PDF, as many as you like.",
    drop_here: "Drop files here or tap to choose", drop_types: "Photos or PDF",
    files_n: "{n} files · {size}", remove: "Remove",
    notes_ph: "Notes in any language: birth place, marital status, parents (names, birth dates, places), home address, "
      + "phone, email, school, course dates, address in Germany…",
    analyse: "🧠 Scan with AI", preparing: "Preparing your files…", uploading: "Uploading…",
    scanning: "Reading your documents with AI…", scanning_part: "Reading your documents with AI… part {i} of {n}",
    keep_open: "You can keep using Telegram; the result is saved even if this window closes.",
    privacy: "The files go to Google's Gemini AI for reading and are not stored by the bot.",
    sum_title: "Scan result", result: "🤖 {f} answers filled by the AI · {u} to check · {i} not valid",
    ai_list: "🤖 Filled by the AI ({n}): check against your documents", missing_list: "❗ Missing ({n}): tap to fill",
    nothing_missing: "✅ Nothing missing.",
    review_title: "2. Check and complete the answers", only_missing: "Show only what's missing or from the AI",
    left: "{n} left", all_done: "All answers complete",
    use: "Use", ai_sug: "🤖 AI suggestion: {v}", ai_bad: "🤖 The AI read “{v}”, but: {why}",
    ai_mark: "🤖 from the AI, please check", decl: "You always answer this yourself.",
    skip: "Not applicable", choose: "Choose…", country_ph: "Type a country",
    finish_title: "3. Finish", save_json: "💾 Save answers (JSON)", json_sent: "The JSON file was sent to the chat.",
    create: "📄 Create PDF", n_left: "{n} answers left", confirm_fill: "Create the VIDEX PDF now? It arrives in the chat in about a minute.",
    filling: "✅ The PDF is being created. It arrives in the chat in about a minute.",
    data_title: "Saved data", data_text: "Your answers are stored encrypted for this profile so you don't have to type "
      + "them again. Delete them here at any time.",
    delete_saved: "🗑 Delete saved answers", confirm_delete: "Delete all saved VIDEX answers of this profile? This cannot be undone.",
    deleted: "Saved answers deleted.", saving_failed: "Could not connect. Check your internet and try again.",
    err_busy: "Already working on it. Please wait.", err_quota: "Daily limit for AI scans reached. Try again tomorrow.",
    err_ai_busy: "Google's AI is overloaded right now. Try again in a few minutes.",
    err_ai_failed: "The AI could not read this. Try clearer photos, or fill the fields by hand.",
    err_type: "Only photos (JPG, PNG, WEBP, HEIC) and PDF files.", err_size: "A file is too large (max 20 MB).",
    err_total: "The files are too large together. Remove some.", err_count: "Too many files at once. Remove some.",
    err_empty: "Add a file or some notes first.", err_auth: "Session expired. Close and open the app again from the bot.",
    err_videx: "videx.diplo.de is not reachable right now. Try again later.", err_generic: "Something went wrong. Try again.",
    err_incomplete: "Some answers are still missing.", err_nothing: "No answers yet.", err_send: "Could not send to the chat.",
  },
  uz: {
    open_from_bot: "Bu sahifani botdan oching: /videx → 📱 Open VIDEX app.",
    choose_visa: "Viza turini tanlang", saved: "Saqlangan javoblar: {n}",
    upload_title: "1. Hujjatlaringizni qo‘shing",
    upload_text: "Pasportning ma’lumotlar sahifasi (pastidagi ikki qator kod bilan), maktab yoki ish beruvchi xati va "
      + "boshqa hujjatlar. Rasm yoki PDF, istalgancha.",
    drop_here: "Fayllarni shu yerga tashlang yoki tanlash uchun bosing", drop_types: "Rasm yoki PDF",
    files_n: "{n} ta fayl · {size}", remove: "O‘chirish",
    notes_ph: "Istalgan tilda izoh: tug‘ilgan joy, oilaviy holat, ota-ona (ism, tug‘ilgan sana va joy), uy manzili, "
      + "telefon, email, maktab, kurs sanalari, Germaniyadagi manzil…",
    analyse: "🧠 AI bilan skanerlash", preparing: "Fayllar tayyorlanmoqda…", uploading: "Yuklanmoqda…",
    scanning: "Hujjatlaringiz AI bilan o‘qilmoqda…", scanning_part: "Hujjatlaringiz AI bilan o‘qilmoqda… {n} qismdan {i}-qism",
    keep_open: "Telegramdan foydalanishda davom etishingiz mumkin; oyna yopilsa ham natija saqlanadi.",
    privacy: "Fayllar o‘qish uchun Google Gemini AI ga yuboriladi va bot ularni saqlamaydi.",
    sum_title: "Skanerlash natijasi", result: "🤖 AI {f} ta javobni to‘ldirdi · {u} tasini tekshirish kerak · {i} tasi noto‘g‘ri",
    ai_list: "🤖 AI to‘ldirgan ({n}): hujjatlaringiz bilan solishtiring", missing_list: "❗ Yetishmayapti ({n}): to‘ldirish uchun bosing",
    nothing_missing: "✅ Hammasi to‘ldirilgan.",
    review_title: "2. Javoblarni tekshiring va to‘ldiring", only_missing: "Faqat yetishmayotgan va AI to‘ldirganlarni ko‘rsatish",
    left: "{n} ta qoldi", all_done: "Barcha javoblar to‘liq",
    use: "Tanlash", ai_sug: "🤖 AI taklifi: {v}", ai_bad: "🤖 AI “{v}” deb o‘qidi, lekin: {why}",
    ai_mark: "🤖 AI to‘ldirdi, tekshiring", decl: "Bunga har doim o‘zingiz javob berasiz.",
    skip: "Taalluqli emas", choose: "Tanlang…", country_ph: "Davlat nomini yozing",
    finish_title: "3. Yakunlash", save_json: "💾 Javoblarni saqlash (JSON)", json_sent: "JSON fayl chatga yuborildi.",
    create: "📄 PDF yaratish", n_left: "{n} ta javob qoldi", confirm_fill: "VIDEX PDF hozir yaratilsinmi? U taxminan bir daqiqada chatga keladi.",
    filling: "✅ PDF yaratilmoqda. U taxminan bir daqiqada chatga keladi.",
    data_title: "Saqlangan ma’lumotlar", data_text: "Javoblaringiz qayta yozmasligingiz uchun shu profil uchun shifrlangan "
      + "holda saqlanadi. Ularni istalgan vaqtda shu yerda o‘chirishingiz mumkin.",
    delete_saved: "🗑 Saqlangan javoblarni o‘chirish", confirm_delete: "Shu profilning barcha saqlangan VIDEX javoblari o‘chirilsinmi? Buni qaytarib bo‘lmaydi.",
    deleted: "Saqlangan javoblar o‘chirildi.", saving_failed: "Ulanib bo‘lmadi. Internetni tekshirib, qayta urinib ko‘ring.",
    err_busy: "Allaqachon bajarilmoqda. Kuting.", err_quota: "AI skanerlashning kunlik limiti tugadi. Ertaga urinib ko‘ring.",
    err_ai_busy: "Google AI hozir band. Bir necha daqiqadan so‘ng urinib ko‘ring.",
    err_ai_failed: "AI buni o‘qiy olmadi. Aniqroq rasm yuboring yoki maydonlarni qo‘lda to‘ldiring.",
    err_type: "Faqat rasm (JPG, PNG, WEBP, HEIC) va PDF fayllar.", err_size: "Fayl juda katta (ko‘pi bilan 20 MB).",
    err_total: "Fayllar birgalikda juda katta. Ba’zilarini olib tashlang.", err_count: "Bir vaqtda juda ko‘p fayl. Ba’zilarini olib tashlang.",
    err_empty: "Avval fayl yoki izoh qo‘shing.", err_auth: "Sessiya tugadi. Ilovani yopib, botdan qayta oching.",
    err_videx: "videx.diplo.de hozir ishlamayapti. Keyinroq urinib ko‘ring.", err_generic: "Xatolik yuz berdi. Qayta urinib ko‘ring.",
    err_incomplete: "Ba’zi javoblar hali yetishmayapti.", err_nothing: "Hali javob yo‘q.", err_send: "Chatga yuborib bo‘lmadi.",
  },
};
let lang = "en";
const t = (k, v = {}) => ((T[lang] && T[lang][k]) || T.en[k] || k).replace(/\{(\w+)\}/g, (_, x) => String(v[x] ?? ""));

const st = { visa: null, state: null, countries: [], byName: new Map(), files: [], notes: "", onlyMissing: false,
             errors: {}, drafts: {}, result: null, filling: false, polling: false };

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
const sleep = ms => new Promise(r => setTimeout(r, ms));
function haptic(kind) { try { tg.HapticFeedback.notificationOccurred(kind); } catch (e) { /* not in Telegram */ } }
function alertMsg(text) { if (tg && tg.showAlert) tg.showAlert(text); else alert(text); }
function confirmMsg(text) {
  return new Promise(res => (tg && tg.showConfirm ? tg.showConfirm(text, res) : res(confirm(text))));
}
function overlay(text, sub) {
  document.getElementById("overlay-text").textContent = text || "";
  const s = document.getElementById("overlay-sub");
  if (s) s.textContent = sub || "";
  document.getElementById("overlay").hidden = !text;
}
function guardClose(on) {               // ask before Telegram closes the app while a scan is running
  try { on ? tg.enableClosingConfirmation() : tg.disableClosingConfirmation(); } catch (e) { /* old client */ }
}
const fmtSize = n => n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
const allQs = () => st.state.sections.flatMap(x => x.questions);
const ERR = { busy: "err_busy", quota: "err_quota", ai_busy: "err_ai_busy", ai_failed: "err_ai_failed", type: "err_type",
  size: "err_size", total: "err_total", count: "err_count", empty: "err_empty", auth: "err_auth",
  videx_unreachable: "err_videx", incomplete: "err_incomplete", nothing: "err_nothing", send: "err_send" };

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
  try { tg.disableVerticalSwipes(); } catch (e) { /* older Telegram: swipe down may close the app */ }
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
    if (s.job && s.job.status === "done" && s.job.result) st.result = s.job.result;
    setState(s, true);
    if (s.job && s.job.status === "running") pollScan();        // reopened while a scan is running
  } catch (e) { $app.replaceChildren(el("p", { class: "card center", text: e.message })); }
}

/* ---------------------------------------------------------------- rendering */
const keysOf = s => s.sections.flatMap(x => x.questions.map(q => q.key)).join(",");

function setState(s, full, key) {
  const before = st.state ? keysOf(st.state) : "";
  st.state = s;
  if (full || keysOf(s) !== before) render();      // questions appeared or disappeared: redraw, keep focus
  else if (key) {                                   // only the saved question changes; focus elsewhere stays
    const q = allQs().find(x => x.key === key);
    const old = document.getElementById(`q-${key}`);
    if (q && old) old.replaceWith(renderQuestion(q));
  }
  updateHeader();
  swap("summary", renderSummary());
  swap("finish", renderFinish());
  updateMainButton();
}

function swap(id, node) {
  const old = document.getElementById(id);
  if (old && node) old.replaceWith(node);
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
    const qs = sec.questions.filter(q => !st.onlyMissing || !q.answered || q.ai || q.suggest || q.bad || st.errors[q.key]);
    if (!qs.length) return null;
    const left = sec.questions.filter(q => !q.answered).length;
    return el("details", { class: "sec", open: left > 0 || st.onlyMissing || qs.some(q => q.ai) },
      el("summary", {}, el("span", { text: sec.name }), el("span", { id: `cnt-${sec.name}`, class: "count" })),
      qs.map(renderQuestion));
  });
  $app.replaceChildren(header, renderUpload(), renderSummary(),
    el("h2", { class: "review", text: t("review_title") }),
    el("label", { class: "filter" },
      el("input", { type: "checkbox", checked: st.onlyMissing, onchange: e => { st.onlyMissing = e.target.checked; render(); } }),
      t("only_missing")),
    ...sections.filter(Boolean), renderFinish(), renderDanger());       // spread: replaceChildren takes nodes, not a list
  if (focused) { const f = document.querySelector(`[data-key="${CSS.escape(focused)}"]`); if (f) f.focus(); }
}

/* --- result summary: what the AI filled and what is missing, each line jumps to its field */
function renderSummary() {
  const qs = allQs();
  const ai = qs.filter(q => q.ai && q.answered);
  const missing = qs.filter(q => !q.answered);
  if (!st.result && !ai.length && !st.state.done) return el("div", { id: "summary", hidden: true });
  const link = (q, text) => el("li", {}, el("button", { class: "link left", text, onclick: () => jumpTo(q.key) }));
  return el("div", { id: "summary", class: "card" },
    el("h2", { text: t("sum_title") }),
    st.result ? el("div", { class: "banner", text: t("result", st.result) }) : null,
    ai.length ? el("details", { class: "list", open: true },
      el("summary", { text: t("ai_list", { n: ai.length }) }),
      el("ul", {}, ai.map(q => link(q, `${q.label}: ${q.shown}`)))) : null,
    missing.length ? el("details", { class: "list", open: true },
      el("summary", { text: t("missing_list", { n: missing.length }) }),
      el("ul", {}, missing.map(q => link(q, q.label))))
      : el("p", { text: t("nothing_missing") }));
}

function jumpTo(key) {
  let node = document.getElementById(`q-${key}`);
  if (!node && st.onlyMissing) { st.onlyMissing = false; render(); node = document.getElementById(`q-${key}`); }
  if (!node) return;
  const d = node.closest("details"); if (d) d.open = true;
  node.scrollIntoView({ behavior: "smooth", block: "center" });
  node.classList.add("flash"); setTimeout(() => node.classList.remove("flash"), 1500);
  const f = node.querySelector("input,select,.seg button"); if (f) setTimeout(() => f.focus({ preventScroll: true }), 400);
}

/* --- files: drop or pick, shown as a list of names (no previews) */
const OK_TYPES = ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif", "application/pdf"];
const EXT_TYPE = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp", heic: "image/heic",
                   heif: "image/heif", pdf: "application/pdf" };
const typeOf = f => (f.type || EXT_TYPE[((f.name.match(/\.(\w+)$/) || [])[1] || "").toLowerCase()] || "").toLowerCase();
const MAX_MB = 20;

function addFiles(list) {
  const problems = new Set();
  for (const f of list) {
    if (!OK_TYPES.includes(typeOf(f))) { problems.add(t("err_type")); continue; }
    if (f.size > MAX_MB * 1048576 && typeOf(f) === "application/pdf") { problems.add(t("err_size")); continue; }
    if (st.files.some(x => x.name === f.name && x.size === f.size)) continue;           // same file twice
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
      el("span", { class: "fname", text: `${typeOf(f) === "application/pdf" ? "📄" : "🖼"} ${f.name}` }),
      el("span", { class: "fsize", text: fmtSize(f.size) }),
      el("button", { class: "link", text: "✕", "aria-label": t("remove"),
                     onclick: () => { st.files.splice(i, 1); renderFiles(); } }))));
  const c = document.getElementById("files-count");
  if (c) c.textContent = st.files.length ? t("files_n", { n: st.files.length, size: fmtSize(st.files.reduce((s, f) => s + f.size, 0)) }) : "";
}

function renderUpload() {
  // The real file input covers the whole zone (invisible): a tap opens the picker, and a file dropped on it is
  // taken by the browser itself, which works even where Telegram's webview doesn't pass drag events to the page.
  const input = el("input", { type: "file", multiple: true, class: "cover", "aria-label": t("drop_here"),
    accept: "image/*,application/pdf,.heic,.heif,.pdf",
    onchange: e => { addFiles(e.target.files); e.target.value = ""; } });
  const zone = el("div", { class: "drop" }, el("div", { class: "drop-icon", text: "📥" }),
    el("div", { text: t("drop_here") }), el("div", { class: "small muted", text: t("drop_types") }), input);
  zone.addEventListener("dragenter", () => zone.classList.add("over"));
  zone.addEventListener("dragleave", e => { if (!zone.contains(e.relatedTarget)) zone.classList.remove("over"); });
  zone.addEventListener("drop", () => zone.classList.remove("over"));
  const notes = el("textarea", { id: "notes", placeholder: t("notes_ph"), maxlength: "30000" });
  notes.value = st.notes || "";
  notes.addEventListener("input", () => { st.notes = notes.value; });
  const card = el("div", { class: "card" },
    el("h2", { text: t("upload_title") }), el("p", { class: "muted small", text: t("upload_text") }),
    zone, el("div", { id: "files-count", class: "small muted mt" }), el("ul", { id: "files", class: "files" }), notes,
    el("button", { class: "full mt", text: t("analyse"), onclick: analyse }),
    el("p", { class: "muted small", text: t("privacy") }));
  setTimeout(renderFiles, 0);
  return card;
}

function renderQuestion(q) {
  const cls = "q" + (!q.answered ? " missing" : q.ai ? " aifilled" : "");
  const state = q.answered ? (q.ai ? "🤖" : "✓") : "❗";
  const box = el("div", { id: `q-${q.key}`, class: cls },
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
    return el("select", { id, "data-key": q.key, onchange: e => save(q.key, e.target.value || null) },
      el("option", { value: "", text: t("choose") }),
      q.options.map(([k, lab]) => el("option", { value: k, text: lab, selected: q.value === k })));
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

function renderFinish() {
  const s = st.state, left = s.total - s.done;
  return el("div", { id: "finish", class: "card" },
    el("h2", { text: t("finish_title") }),
    st.filling ? el("div", { class: "banner", text: t("filling") }) : null,
    el("div", { class: "row two" },
      el("button", { class: "ghost", text: t("save_json"), disabled: !s.done, onclick: exportJson }),
      el("button", { text: left ? t("n_left", { n: left }) : t("create"), onclick: onMain })));
}

function renderDanger() {
  return el("div", { class: "card" },
    el("h2", { text: t("data_title") }), el("p", { class: "muted small", text: t("data_text") }),
    el("button", { class: "danger full", text: t("delete_saved"), onclick: forget }));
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

/* Photos are shrunk before upload (long side 2000 px, JPEG): faster, less memory, many files fit one AI request. */
async function shrink(f) {
  const type = typeOf(f);
  if (!type.startsWith("image/") || f.size < 600 * 1024) return { blob: f, type, name: f.name };
  try {
    const img = await createImageBitmap(f);
    const k = Math.min(1, 2000 / Math.max(img.width, img.height));
    const c = document.createElement("canvas");
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    if (img.close) img.close();
    const blob = await new Promise(res => c.toBlob(res, "image/jpeg", 0.85));
    if (blob && blob.size < f.size) return { blob, type: "image/jpeg", name: f.name.replace(/\.\w+$/, "") + ".jpg" };
  } catch (e) { /* e.g. HEIC outside Safari: send the original */ }
  return { blob: f, type, name: f.name };
}

async function analyse() {
  const notes = (st.notes || "").trim();
  if (!st.files.length && !notes) return alertMsg(t("err_empty"));
  guardClose(true);
  overlay(t("preparing"));
  try {
    const fd = new FormData();
    fd.append("visa", st.visa);
    fd.append("notes", notes);
    for (const f of st.files) {
      const x = await shrink(f);
      fd.append("file", x.type === x.blob.type ? x.blob : new Blob([x.blob], { type: x.type }), x.name);
    }
    overlay(t("uploading"), t("keep_open"));
    await api("analyse", { method: "POST", body: fd });
    st.files = []; st.notes = "";
    await pollScan();
  } catch (e) { haptic("error"); alertMsg(e.message); }
  finally { overlay(""); guardClose(false); }
}

async function pollScan() {
  if (st.polling) return;
  st.polling = true;
  guardClose(true);
  try {
    for (let i = 0; i < 400; i++) {                 // up to ~15 minutes
      const r = await api("scan");
      const j = r.job;
      if (!j) break;
      if (j.status === "running") {
        overlay(j.steps > 1 ? t("scanning_part", { i: Math.max(1, j.step), n: j.steps }) : t("scanning"), t("keep_open"));
        await sleep(2000);
        continue;
      }
      overlay("");
      if (j.status === "error") { haptic("error"); alertMsg(t(ERR[j.error] || "err_generic")); break; }
      st.result = { f: j.result.filled, u: j.result.unsure, i: j.result.invalid };
      haptic("success");
      if (r.state) setState(r.state, true);
      const sum = document.getElementById("summary");
      if (sum) sum.scrollIntoView({ behavior: "smooth", block: "start" });
      break;
    }
  } catch (e) { alertMsg(e.message); }
  finally { st.polling = false; overlay(""); guardClose(false); }
}

async function exportJson() {
  try { await postJSON("export", {}); haptic("success"); alertMsg(t("json_sent")); }
  catch (e) { alertMsg(e.message); }
}

async function forget() {
  if (!(await confirmMsg(t("confirm_delete")))) return;
  try {
    await postJSON("forget", {});
    haptic("success");
    Object.assign(st, { result: null, errors: {}, drafts: {}, files: [], notes: "", filling: false });
    alertMsg(t("deleted"));
    await openVisa(st.visa);
  } catch (e) { alertMsg(e.message); }
}

function updateMainButton() {
  if (!tg || !tg.MainButton) return;
  const s = st.state, left = s.total - s.done;
  tg.MainButton.setText(left ? t("n_left", { n: left }) : t("create"));
  tg.MainButton.show();
}

function firstMissing() {
  for (const q of allQs()) if (!q.answered) return q.key;
  return null;
}

async function onMain() {
  const key = firstMissing();
  if (key) return jumpTo(key);
  if (!(await confirmMsg(t("confirm_fill")))) return;
  try {
    if (tg.MainButton) tg.MainButton.showProgress();
    await postJSON("fill", {});
    st.filling = true;
    haptic("success");
    swap("finish", renderFinish());
    document.getElementById("finish").scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (e) { alertMsg(e.message); }
  finally { if (tg.MainButton) tg.MainButton.hideProgress(); }
}

/* a file dropped anywhere else on the page is added too, instead of the webview opening it */
window.addEventListener("dragover", e => {
  if (!(e.target && e.target.classList && e.target.classList.contains("cover"))) e.preventDefault();
});
window.addEventListener("drop", e => {
  if (e.target && e.target.classList && e.target.classList.contains("cover")) return;   // the input takes it
  e.preventDefault();
  if (e.dataTransfer && e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
});

if (tg && tg.MainButton) tg.MainButton.onClick(onMain);
start();
