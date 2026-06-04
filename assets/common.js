/* Shared bootstrap: auth, i18n, compact nav, fetch wrapper, floating AI chat
 * widget, medication alarm (sound), and notification loop. Loaded everywhere. */

window.MA = window.MA || {};

// ---------- Auth state ----------
MA.token = localStorage.getItem("ma_token") || null;
MA.user = null;
MA.apiBase = window.API_BASE_URL || "";

// ---------- Theme (light / dark) ----------
const MOON_SVG = '<svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/></svg>';
const SUN_SVG = '<svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>';

MA.theme = localStorage.getItem("ma_theme") || "light";
// Apply immediately (before the nav paints) to avoid a flash.
document.documentElement.classList.toggle("dark", MA.theme === "dark");

// In day mode show the moon (tap to go night); in night mode show the sun.
MA.themeIcon = function () { return MA.theme === "dark" ? SUN_SVG : MOON_SVG; };

MA.applyTheme = function () {
  document.documentElement.classList.toggle("dark", MA.theme === "dark");
  const btn = document.getElementById("ma-theme-btn");
  if (btn) btn.innerHTML = MA.themeIcon();
};

MA.toggleTheme = function () {
  MA.theme = MA.theme === "dark" ? "light" : "dark";
  localStorage.setItem("ma_theme", MA.theme);
  MA.applyTheme();
};

const AUTH_PAGES = ["/login.html"];
function isAuthPage() {
  return AUTH_PAGES.some((p) => location.pathname.endsWith(p));
}

MA.saveSession = function (token, user) {
  MA.token = token; MA.user = user;
  localStorage.setItem("ma_token", token);
};
MA.clearSession = function () {
  MA.token = null; MA.user = null;
  localStorage.removeItem("ma_token");
};
MA.logout = async function () {
  try { await MA.api("/api/auth/logout", { method: "POST" }); } catch (e) {}
  MA.clearSession();
  location.href = "/login.html";
};

// ---------- API wrapper ----------
MA.api = async function (path, opts = {}) {
  const headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
  if (MA.token) headers["Authorization"] = "Bearer " + MA.token;
  if (opts.body && !(opts.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(MA.apiBase + path, { ...opts, headers });
  if (res.status === 401 && !isAuthPage()) {
    MA.clearSession(); location.href = "/login.html";
    throw new Error("Not authenticated");
  }
  const ct = res.headers.get("content-type") || "";
  const body = ct.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const d = body && body.detail;
    const msg = d ? (d.errors ? d.errors.join("; ") : d) : `HTTP ${res.status}`;
    const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    err.status = res.status; err.body = body;
    throw err;
  }
  return body;
};

MA.loadMe = async function () {
  if (!MA.token) return null;
  try { const r = await MA.api("/api/auth/me"); MA.user = r.user; return MA.user; }
  catch (e) { MA.clearSession(); return null; }
};

// ---------- i18n ----------
MA.lang = localStorage.getItem("ma_lang") || "uz";
MA.langNames = { uz: "O'zbekcha", en: "English", ru: "Русский" };
MA.dict = {
  uz: {
    appName: "MediAssist", appTagline: "Sog'liq yordamchingiz",
    nav: { home: "Bosh", diagnose: "Tekshiruv", history: "Tarix", meds: "Dorilar", appts: "Qabullar", staff: "Savollar", admin: "Admin", profile: "Profil" },
    common: { save: "Saqlash", delete: "O'chirish", cancel: "Bekor", edit: "Tahrirlash", add: "Qo'shish", loading: "Yuklanmoqda...", none: "Hozircha bo'sh.", confirmDelete: "O'chirilsinmi?", enableNotifs: "Eslatma", notifsOn: "Yoqilgan", logout: "Chiqish" },
    chat: { title: "AI yordamchi", placeholder: "Savolingizni yozing...", send: "Yuborish", escalated: "Savol shifokorga yuborildi.", waiting: "Shifokor javobini kutmoqda", empty: "Savol bering — darhol javob olasiz.", popular: "Ko'p so'raladigan savollar" },
    alarm: { title: "Dori vaqti!", take: "Qabul qildim", tookAppt: "Qabulga bordim", snooze: "5 daqiqa keyin", appt: "Shifokor qabuli" },
    rem: { prompt: "Eslatmalarni yoqishni xohlaysizmi?", desc: "Dori va qabul vaqtida ovozli eslatma olasiz.", enable: "Yoqish", later: "Keyinroq", enabled: "Eslatmalar yoqildi", disabled: "Eslatmalar o'chirildi", on: "Eslatmalar yoqilgan", off: "Eslatmalar o'chirilgan", turnOn: "Yoqish", turnOff: "O'chirish" },
    disclaimer: "Bu yordamchi vosita — shifokor tashxisini almashtirmaydi.",
  },
  en: {
    appName: "MediAssist", appTagline: "Your health helper",
    nav: { home: "Home", diagnose: "Checkup", history: "History", meds: "Meds", appts: "Visits", staff: "Questions", admin: "Admin", profile: "Profile" },
    common: { save: "Save", delete: "Delete", cancel: "Cancel", edit: "Edit", add: "Add", loading: "Loading...", none: "Nothing yet.", confirmDelete: "Delete this?", enableNotifs: "Reminders", notifsOn: "On", logout: "Log out" },
    chat: { title: "AI Assistant", placeholder: "Type your question...", send: "Send", escalated: "Sent to a doctor.", waiting: "Waiting for a doctor", empty: "Ask a question — get an instant answer.", popular: "Popular questions" },
    alarm: { title: "Medication time!", take: "Taken", tookAppt: "I attended", snooze: "Snooze 5 min", appt: "Doctor appointment" },
    rem: { prompt: "Do you want to enable reminders?", desc: "Get a sound alert at medication and appointment times.", enable: "Enable", later: "Later", enabled: "Reminders enabled", disabled: "Reminders disabled", on: "Reminders are on", off: "Reminders are off", turnOn: "Turn on", turnOff: "Turn off" },
    disclaimer: "This is a support tool — it does not replace a doctor's diagnosis.",
  },
  ru: {
    appName: "MediAssist", appTagline: "Ваш помощник по здоровью",
    nav: { home: "Главная", diagnose: "Осмотр", history: "История", meds: "Лекарства", appts: "Приёмы", staff: "Вопросы", admin: "Админ", profile: "Профиль" },
    common: { save: "Сохранить", delete: "Удалить", cancel: "Отмена", edit: "Изменить", add: "Добавить", loading: "Загрузка...", none: "Пока пусто.", confirmDelete: "Удалить это?", enableNotifs: "Напоминания", notifsOn: "Вкл", logout: "Выход" },
    chat: { title: "AI помощник", placeholder: "Напишите свой вопрос...", send: "Отправить", escalated: "Вопрос отправлен врачу.", waiting: "Ожидание ответа врача", empty: "Задайте вопрос — получите мгновенный ответ.", popular: "Популярные вопросы" },
    alarm: { title: "Время приёма лекарства!", take: "Принял", tookAppt: "Был на приёме", snooze: "Отложить на 5 мин", appt: "Приём у врача" },
    rem: { prompt: "Включить напоминания?", desc: "Получайте звуковое уведомление во время приёма лекарств и визитов.", enable: "Включить", later: "Позже", enabled: "Напоминания включены", disabled: "Напоминания отключены", on: "Напоминания включены", off: "Напоминания отключены", turnOn: "Включить", turnOff: "Отключить" },
    disclaimer: "Это вспомогательный инструмент — он не заменяет диагноз врача.",
  },
};
MA.t = function (path) {
  const parts = path.split("."); let cur = MA.dict[MA.lang];
  for (const p of parts) { if (!cur) return path; cur = cur[p]; }
  return cur ?? path;
};
MA.applyI18n = function () {
  document.documentElement.lang = MA.lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const t = MA.t(el.getAttribute("data-i18n")); if (typeof t === "string") el.textContent = t;
  });
  document.querySelectorAll("[data-i18n-key]").forEach((el) => {
    const t = MA.t(el.dataset.i18nKey); if (typeof t === "string") el.textContent = t;
  });
  document.querySelectorAll(".ma-lang-btn").forEach((b) => b.classList.toggle("active", b.dataset.lang === MA.lang));
};
MA.setLang = function (lang) {
  MA.lang = lang; localStorage.setItem("ma_lang", lang);
  MA.applyI18n();
  MA._langToast(lang);
  document.dispatchEvent(new CustomEvent("ma:lang", { detail: { lang } }));
};

MA._langToastT = null;
MA._langToast = function (lang) {
  let el = document.getElementById("ma-lang-toast");
  if (!el) { el = document.createElement("div"); el.id = "ma-lang-toast"; document.body.appendChild(el); }
  el.textContent = "🌐 " + (MA.langNames[lang] || lang);
  el.className = "ma-lang-toast show";
  clearTimeout(MA._langToastT);
  MA._langToastT = setTimeout(() => { el.className = "ma-lang-toast"; }, 1400);
  // pop the active language buttons
  document.querySelectorAll(".ma-lang-btn.active").forEach((b) => {
    b.classList.remove("ma-pop"); void b.offsetWidth; b.classList.add("ma-pop");
  });
};

// ---------- Icons ----------
const ICON = {
  home: 'M3 11l9-8 9 8M5 10v10a1 1 0 001 1h4v-6h4v6h4a1 1 0 001-1V10',
  diagnose: 'M9 2v6l-4 7a3 3 0 003 4h8a3 3 0 003-4l-4-7V2M8 2h8',
  history: 'M12 8v4l3 3M3 12a9 9 0 109-9 9 9 0 00-7.5 4M3 4v4h4',
  meds: 'M10.5 20.5l-7-7a4.95 4.95 0 117-7l7 7a4.95 4.95 0 11-7 7zM7 7l10 10',
  appts: 'M8 2v4m8-4v4M3 10h18M5 4h14a2 2 0 012 2v14a2 2 0 01-2 2H5a2 2 0 01-2-2V6a2 2 0 012-2z',
  staff: 'M8 10h8M8 14h5m-9 7l3-3h9a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v13z',
  admin: 'M12 2l8 4v6c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6l8-4z',
  profile: 'M16 14a4 4 0 10-8 0M12 7a3 3 0 100 6 3 3 0 000-6zM4 21a8 8 0 0116 0',
};
function svg(path, cls) {
  return `<svg class="${cls || "w-5 h-5"}" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
}

// ---------- Compact nav ----------
MA.renderNav = function (activeKey) {
  const items = [
    ["home", "/index.html"],
    ["diagnose", "/diagnose.html"],
    ["history", "/history.html"],
    ["meds", "/medications.html"],
    ["appts", "/appointments.html"],
  ];
  const role = MA.user?.role;
  if (role === "doctor" || role === "admin") items.push(["staff", "/staff.html"]);
  if (role === "admin") items.push(["admin", "/admin.html"]);

  const navLink = (k, href) =>
    `<a href="${href}" class="ma-nav-link group flex flex-col items-center justify-center px-3 py-1 rounded-lg ${k === activeKey ? "text-brand-700" : "text-slate-500 hover:text-slate-800"}">
       <span class="${k === activeKey ? "bg-brand-50" : "group-hover:bg-slate-100"} rounded-lg px-2.5 py-1">${svg(ICON[k])}</span>
       <span class="text-[11px] mt-0.5" data-i18n="nav.${k}">${k}</span>
     </a>`;

  const initial = (MA.user?.name || MA.user?.email || "?")[0].toUpperCase();

  document.getElementById("ma-nav").innerHTML = `
    <header class="bg-white/95 backdrop-blur border-b border-slate-200 sticky top-0 z-30">
      <div class="max-w-5xl mx-auto px-3 h-14 flex items-center justify-between gap-2">
        <a href="/index.html" class="flex items-center gap-2 shrink-0">
          <div class="w-9 h-9 rounded-xl bg-brand-500 text-white flex items-center justify-center shadow-sm">
            ${svg("M12 8v8m-4-4h8M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z")}
          </div>
          <span class="font-bold text-slate-900 hidden sm:block" data-i18n="appName">MediAssist</span>
        </a>

        <nav class="flex items-center gap-0.5">
          ${items.map(([k, h]) => navLink(k, h)).join("")}
        </nav>

        <div class="flex items-center gap-1.5">
          <button id="ma-header-chat" title="${MA.t("chat.title")}" class="w-9 h-9 rounded-full border border-slate-200 text-brand-600 hover:bg-brand-50 flex items-center justify-center">
            ${svg("M21 11.5a8.38 8.38 0 01-8.5 8.5 8.5 8.5 0 01-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 01-.9-3.8 8.5 8.5 0 018.5-8.5 8.38 8.38 0 018.5 8.5z")}
          </button>
          <button id="ma-theme-btn" title="Theme" class="w-9 h-9 rounded-full border border-slate-200 text-slate-600 hover:bg-slate-100 flex items-center justify-center">${MA.themeIcon()}</button>
          <div class="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
            <button class="ma-lang-btn px-2 py-1 rounded-md font-bold" data-lang="uz">UZ</button>
            <button class="ma-lang-btn px-2 py-1 rounded-md font-bold" data-lang="en">EN</button>
            <button class="ma-lang-btn px-2 py-1 rounded-md font-bold" data-lang="ru">RU</button>
          </div>
          <a href="/profile.html" title="${MA.t("nav.profile")}" class="w-9 h-9 rounded-full bg-brand-100 text-brand-700 font-bold flex items-center justify-center hover:ring-2 hover:ring-brand-200">${initial}</a>
        </div>
      </div>
    </header>
    <div class="bg-amber-50 border-b border-amber-200 text-amber-800 text-xs">
      <div class="max-w-5xl mx-auto px-3 py-1" data-i18n="disclaimer"></div>
    </div>`;

  document.querySelectorAll(".ma-lang-btn").forEach((b) => b.addEventListener("click", () => MA.setLang(b.dataset.lang)));
  const hc = document.getElementById("ma-header-chat");
  if (hc) hc.addEventListener("click", MA.toggleChat);
  const tb = document.getElementById("ma-theme-btn");
  if (tb) tb.addEventListener("click", MA.toggleTheme);
  MA.applyI18n();
};

function escapeHtml(s){return String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
MA.escapeHtml = escapeHtml;

// ---------- Floating AI chat widget ----------
MA.initChat = function () {
  if (document.getElementById("ma-chat-toggle")) return;
  const toggle = document.createElement("button");
  toggle.id = "ma-chat-toggle";
  toggle.className = "w-14 h-14 rounded-full bg-brand-600 text-white shadow-lg hover:bg-brand-700 flex items-center justify-center";
  toggle.innerHTML = svg("M21 11.5a8.38 8.38 0 01-8.5 8.5 8.5 8.5 0 01-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 01-.9-3.8 8.5 8.5 0 018.5-8.5 8.38 8.38 0 018.5 8.5z", "w-7 h-7");
  toggle.addEventListener("click", MA.toggleChat);

  const panel = document.createElement("div");
  panel.id = "ma-chat-panel";
  panel.className = "hidden bg-white border border-slate-200 rounded-2xl shadow-2xl overflow-hidden";
  panel.innerHTML = `
    <div class="bg-brand-600 text-white px-4 py-3 flex items-center justify-between">
      <div class="flex items-center gap-2 font-semibold">${svg("M21 11.5a8.38 8.38 0 01-8.5 8.5 8.5 8.5 0 01-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 01-.9-3.8 8.5 8.5 0 018.5-8.5 8.38 8.38 0 018.5 8.5z","w-5 h-5")}<span data-i18n="chat.title">AI yordamchi</span></div>
      <button id="ma-chat-close" class="opacity-80 hover:opacity-100">${svg("M6 6l12 12M18 6L6 18","w-5 h-5")}</button>
    </div>
    <div id="ma-chat-body" class="flex-1 overflow-y-auto p-3 space-y-2 bg-slate-50"></div>
    <form id="ma-chat-form" class="border-t border-slate-100 p-2 flex gap-2">
      <input id="ma-chat-input" class="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm" autocomplete="off" />
      <button class="rounded-xl bg-brand-600 hover:bg-brand-700 text-white px-3 text-sm font-medium" data-i18n="chat.send">Yuborish</button>
    </form>`;

  document.body.appendChild(toggle);
  document.body.appendChild(panel);

  document.getElementById("ma-chat-close").addEventListener("click", MA.toggleChat);
  document.getElementById("ma-chat-input").placeholder = MA.t("chat.placeholder");
  document.getElementById("ma-chat-form").addEventListener("submit", MA._chatSend);
  MA.applyI18n();
  MA._loadFaq();   // preload popular questions for the suggestion chips
  // Switch chip + answer language when the user changes UZ/EN/RU.
  document.addEventListener("ma:lang", () => {
    const inp = document.getElementById("ma-chat-input");
    if (inp) inp.placeholder = MA.t("chat.placeholder");
    const panel = document.getElementById("ma-chat-panel");
    if (panel && !panel.classList.contains("hidden")) MA._chatLoad();
  });
};

MA._faqCache = [];
MA._loadFaq = async function () {
  try { MA._faqCache = await MA.api("/api/questions/faq"); }
  catch (e) { MA._faqCache = []; }
  // If the panel is already open on the empty state, surface the chips now.
  const panel = document.getElementById("ma-chat-panel");
  if (panel && !panel.classList.contains("hidden")) MA._chatLoad();
};

MA._faqText = function (f) {
  // Pick the question in the active language; fall back to en, then uz.
  return f["question_" + MA.lang] || f.question_en || f.question_uz;
};

MA.toggleChat = function () {
  const panel = document.getElementById("ma-chat-panel");
  if (!panel) return;
  panel.classList.toggle("hidden");
  if (!panel.classList.contains("hidden")) {
    MA._chatLoad();
    setTimeout(() => document.getElementById("ma-chat-input")?.focus(), 50);
  }
};

MA._chatRender = function (questions) {
  const body = document.getElementById("ma-chat-body");
  if (!body) return;

  // Hide chips whose text the user has already asked (in any language).
  const asked = new Set();
  questions.forEach((q) => asked.add((q.question || "").trim().toLowerCase()));
  const remaining = (MA._faqCache || []).filter((f) => {
    const candidates = [f.question_uz, f.question_en, f.question_ru].filter(Boolean);
    return !candidates.some((c) => asked.has(c.trim().toLowerCase()));
  });

  const chipsBlock = remaining.length
    ? `<div class="text-[11px] uppercase tracking-wide text-slate-400 px-1 mb-1.5">${MA.t("chat.popular")}</div>
       <div class="flex flex-wrap gap-1.5 px-1 pb-2 ${questions.length ? "border-b border-slate-100 mb-3" : ""}">${
        remaining
          .map((f) => `<button data-faq-idx="${MA._faqCache.indexOf(f)}" class="ma-faq-chip text-xs rounded-full border border-slate-200 px-3 py-1.5 bg-white text-slate-700 hover:bg-brand-50 hover:border-brand-200">${escapeHtml(MA._faqText(f))}</button>`)
          .join("")
       }</div>`
    : "";

  const messagesHtml = !questions.length
    ? `<div class="text-center text-slate-400 text-sm py-4">${MA.t("chat.empty")}</div>`
    : questions.slice().reverse().map((q) => {
        const ans = q.status === "ai" && q.ai_answer
          ? (q.ai_answer[MA.lang] || q.ai_answer.en || q.ai_answer.uz)
          : (q.status === "doctor" && q.doctor_answer ? q.doctor_answer : null);
        const botText = ans || `⏳ ${MA.t("chat.waiting")}…`;
        return `
          <div class="flex justify-end"><div class="ma-bubble-user px-3 py-2 text-sm max-w-[85%] ma-pop">${escapeHtml(q.question)}</div></div>
          <div class="flex justify-start"><div class="ma-bubble-bot px-3 py-2 text-sm max-w-[85%] ma-pop">${escapeHtml(botText)}${q.status === "doctor" && q.answered_by ? `<div class="text-[10px] text-slate-400 mt-1">— ${escapeHtml(q.answered_by)}</div>` : ""}</div></div>`;
      }).join("");

  body.innerHTML = chipsBlock + messagesHtml;

  body.querySelectorAll(".ma-faq-chip").forEach((b) => b.addEventListener("click", () => {
    const f = MA._faqCache[+b.dataset.faqIdx];
    if (!f) return;
    const input = document.getElementById("ma-chat-input");
    input.value = MA._faqText(f);
    document.getElementById("ma-chat-form").requestSubmit();
  }));

  body.scrollTop = body.scrollHeight;
};

MA._chatLoad = async function () {
  try { MA._chatRender(await MA.api("/api/questions")); } catch (e) {}
};

MA._chatSend = async function (e) {
  e.preventDefault();
  const input = document.getElementById("ma-chat-input");
  const text = input.value.trim();
  if (text.length < 3) return;
  input.value = "";
  try {
    const r = await MA.api("/api/questions", { method: "POST", body: JSON.stringify({ question: text }) });
    await MA._chatLoad();
    if (r.escalated) {
      const body = document.getElementById("ma-chat-body");
      const note = document.createElement("div");
      note.className = "text-center text-[11px] text-amber-700 bg-amber-50 rounded-lg py-1.5 ma-pop";
      note.textContent = MA.t("chat.escalated");
      body.appendChild(note); body.scrollTop = body.scrollHeight;
    }
  } catch (err) { /* shown via redirect on 401 */ }
};

// ---------- Audio alarm + reminder loop ----------
MA._audioCtx = null;
MA._ensureAudio = function () {
  if (!MA._audioCtx) {
    try { MA._audioCtx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) {}
  }
  if (MA._audioCtx && MA._audioCtx.state === "suspended") MA._audioCtx.resume();
  return MA._audioCtx;
};
// Unlock audio on first user gesture (browsers block autoplay otherwise).
window.addEventListener("click", () => MA._ensureAudio(), { once: true });

MA._beep = function () {
  const ctx = MA._audioCtx; if (!ctx) return;
  const t0 = ctx.currentTime;
  [0, 0.18, 0.36].forEach((off) => {
    const osc = ctx.createOscillator(); const gain = ctx.createGain();
    osc.type = "sine"; osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.0001, t0 + off);
    gain.gain.exponentialRampToValueAtTime(0.35, t0 + off + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + off + 0.15);
    osc.connect(gain); gain.connect(ctx.destination);
    osc.start(t0 + off); osc.stop(t0 + off + 0.16);
  });
};

MA._alarmTimer = null;
MA._currentAlarm = null;
MA._MAX_ALARM_RINGS = 5;   // ~10 seconds of ringing, then silent.

MA.showAlarm = function (opts) {
  const { icon, title, lines, sound, kind } = opts || {};
  const modal = document.getElementById("ma-alarm");
  if (!modal) return;
  MA._currentAlarm = opts;
  modal.querySelector("#ma-alarm-icon").textContent = icon || "💊";
  modal.querySelector("#ma-alarm-title").textContent = title || MA.t("alarm.title");
  modal.querySelector("#ma-alarm-lines").innerHTML = (lines || []).map((l) => `<div>${escapeHtml(l)}</div>`).join("");
  // Pick the correct confirmation label: medications "Qabul qildim",
  // appointments "Qabulga bordim".
  const takeKey = kind === "appt" ? "alarm.tookAppt" : "alarm.take";
  const takeBtn = modal.querySelector("#ma-alarm-take");
  takeBtn.setAttribute("data-i18n", takeKey);
  takeBtn.textContent = MA.t(takeKey);
  modal.classList.add("show");
  if (sound) {
    MA._ensureAudio();
    MA._beep();
    let rings = 1;
    clearInterval(MA._alarmTimer);
    MA._alarmTimer = setInterval(() => {
      if (rings >= MA._MAX_ALARM_RINGS) {
        clearInterval(MA._alarmTimer); MA._alarmTimer = null; return;
      }
      MA._beep(); rings++;
    }, 1800);
  }
};
MA.dismissAlarm = function () {
  document.getElementById("ma-alarm")?.classList.remove("show");
  clearInterval(MA._alarmTimer); MA._alarmTimer = null;
};
MA.initAlarm = function () {
  if (document.getElementById("ma-alarm")) return;
  const m = document.createElement("div");
  m.id = "ma-alarm";
  m.innerHTML = `
    <div class="alarm-card bg-white rounded-2xl shadow-2xl w-full max-w-sm mx-4 p-6 text-center">
      <div id="ma-alarm-icon" class="alarm-bell text-5xl mb-2">💊</div>
      <h2 id="ma-alarm-title" class="text-xl font-bold text-slate-900">${MA.t("alarm.title")}</h2>
      <div id="ma-alarm-lines" class="text-slate-600 mt-2 space-y-0.5"></div>
      <div class="flex gap-2 mt-5">
        <button id="ma-alarm-snooze" class="flex-1 rounded-xl border border-slate-200 py-3 font-medium text-slate-700 hover:bg-slate-50" data-i18n="alarm.snooze">5 daqiqa keyin</button>
        <button id="ma-alarm-take" class="flex-1 rounded-xl bg-brand-600 hover:bg-brand-700 text-white py-3 font-semibold alarm-pulse" data-i18n="alarm.take">Qabul qildim</button>
      </div>
    </div>`;
  document.body.appendChild(m);
  document.getElementById("ma-alarm-take").addEventListener("click", MA.dismissAlarm);
  document.getElementById("ma-alarm-snooze").addEventListener("click", () => {
    // Snooze: hide for 5 minutes, then re-fire the SAME alarm so the user
    // doesn't miss it.
    const pending = MA._currentAlarm;
    MA.dismissAlarm();
    MA._snoozeUntil = Date.now() + 5 * 60 * 1000;
    if (pending) setTimeout(() => MA.showAlarm(pending), 5 * 60 * 1000);
  });
  MA.applyI18n();
};

MA._reminderTimer = null;
MA._snoozeUntil = 0;

// Persist the "already-fired" keys across page navigations so an alarm the
// user already dismissed does not re-ring on the next page they open.
(function _initFired() {
  const d = new Date();
  const today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  let arr = [];
  try { arr = JSON.parse(localStorage.getItem("ma_fired") || "[]"); } catch (e) {}
  // Keep only today's keys (they all embed the slot date) so the set never grows forever.
  MA._fired = new Set(arr.filter((k) => k.includes(today)));
  try { localStorage.setItem("ma_fired", JSON.stringify(Array.from(MA._fired))); } catch (e) {}
})();

MA._addFired = function (key) {
  MA._fired.add(key);
  try { localStorage.setItem("ma_fired", JSON.stringify(Array.from(MA._fired))); } catch (e) {}
};

// Reminders are OFF until the user opts in (see the 4-hour prompt below).
MA.remindersOn = function () { return localStorage.getItem("ma_reminders") === "1"; };

MA.enableReminders = function () {
  localStorage.setItem("ma_reminders", "1");
  MA.requestNotifications();   // OS notification permission + unlock audio
  MA.startReminderLoop();
  MA._hideReminderPrompt();
  clearInterval(MA._remPromptTimer);
  MA._toast(MA.t("rem.enabled"));
};
MA.disableReminders = function () {
  localStorage.setItem("ma_reminders", "0");
  clearInterval(MA._reminderTimer); MA._reminderTimer = null;
  MA._toast(MA.t("rem.disabled"));
};

MA.startReminderLoop = function () {
  if (MA._reminderTimer || !MA.token || !MA.remindersOn()) return;
  const tick = async () => {
    if (Date.now() < MA._snoozeUntil) return;
    try {
      const [meds, appts] = await Promise.all([
        MA.api("/api/medications/due?window_minutes=5").catch(() => []),
        MA.api("/api/appointments/due?window_minutes=60").catch(() => []),
      ]);
      meds.forEach((m) => {
        const key = `med-${m.id}-${m.fire_at}`;
        if (MA._fired.has(key)) return;
        MA._addFired(key);
        if ("Notification" in window && Notification.permission === "granted") {
          new Notification(`💊 ${m.name}`, { body: (m.dose ? m.dose + " · " : "") + m.time, icon: "/assets/medical-icon.svg" });
        }
        MA.showAlarm({ icon: "💊", title: MA.t("alarm.title"),
          lines: [`${m.name}${m.dose ? " · " + m.dose : ""}`, m.time], sound: true, kind: "med" });
      });
      appts.forEach((a) => {
        const key = `appt-${a.id}-${a.when_at}`;
        if (MA._fired.has(key)) return;
        MA._addFired(key);
        if ("Notification" in window && Notification.permission === "granted") {
          new Notification(`🩺 ${a.doctor_name}`, { body: a.when_at, icon: "/assets/medical-icon.svg" });
        }
        MA.showAlarm({ icon: "🩺", title: MA.t("alarm.appt"),
          lines: [a.doctor_name + (a.specialty ? " · " + a.specialty : ""), a.when_at, a.location || ""].filter(Boolean), sound: true, kind: "appt" });
      });
    } catch (e) {}
  };
  tick();
  MA._reminderTimer = setInterval(tick, 60_000);
};
MA.requestNotifications = async function () {
  if ("Notification" in window) { try { await Notification.requestPermission(); } catch (e) {} }
  MA._ensureAudio();
};

// ---------- 4-hour "enable reminders?" prompt ----------
const FOUR_HOURS = 4 * 60 * 60 * 1000;
MA._remPromptTimer = null;

MA._toast = function (text) {
  let el = document.getElementById("ma-lang-toast");
  if (!el) { el = document.createElement("div"); el.id = "ma-lang-toast"; document.body.appendChild(el); }
  el.textContent = text;
  el.className = "ma-lang-toast show";
  clearTimeout(MA._langToastT);
  MA._langToastT = setTimeout(() => { el.className = "ma-lang-toast"; }, 1600);
};

MA._buildReminderPrompt = function () {
  if (document.getElementById("ma-rem-prompt")) return;
  const el = document.createElement("div");
  el.id = "ma-rem-prompt";
  el.className = "ma-rem-prompt";
  el.innerHTML = `
    <div class="ma-rem-card">
      <div class="text-3xl">🔔</div>
      <div class="flex-1 min-w-0">
        <div class="font-semibold text-slate-900" id="ma-rem-title"></div>
        <div class="text-sm text-slate-500" id="ma-rem-desc"></div>
      </div>
      <div class="flex gap-2 shrink-0">
        <button id="ma-rem-later" class="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"></button>
        <button id="ma-rem-enable" class="rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-semibold"></button>
      </div>
    </div>`;
  document.body.appendChild(el);
  el.querySelector("#ma-rem-later").addEventListener("click", () => {
    localStorage.setItem("ma_rem_prompt_ts", String(Date.now()));
    MA._hideReminderPrompt();
  });
  el.querySelector("#ma-rem-enable").addEventListener("click", () => {
    localStorage.setItem("ma_rem_prompt_ts", String(Date.now()));
    MA.enableReminders();
  });
};

MA._showReminderPrompt = function () {
  if (MA.remindersOn()) return;
  MA._buildReminderPrompt();
  const el = document.getElementById("ma-rem-prompt");
  el.querySelector("#ma-rem-title").textContent = MA.t("rem.prompt");
  el.querySelector("#ma-rem-desc").textContent = MA.t("rem.desc");
  el.querySelector("#ma-rem-later").textContent = MA.t("rem.later");
  el.querySelector("#ma-rem-enable").textContent = MA.t("rem.enable");
  el.classList.add("show");
};
MA._hideReminderPrompt = function () {
  document.getElementById("ma-rem-prompt")?.classList.remove("show");
};

MA._injectRemindersBanner = function () {
  const main = document.querySelector("main");
  if (!main || document.getElementById("ma-rem-banner")) return;
  const b = document.createElement("div");
  b.id = "ma-rem-banner";
  b.className =
    "ma-pop bg-amber-50 border border-amber-200 text-amber-800 rounded-xl p-3 mb-4 flex items-center justify-between gap-3";
  b.innerHTML = `
    <div class="flex items-center gap-2 text-sm"><span class="text-xl">🔔</span><span>${MA.t("rem.off")}</span></div>
    <button id="ma-rem-banner-btn" class="rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-3 py-2 text-sm font-semibold">${MA.t("rem.enable")}</button>
  `;
  main.prepend(b);
  document.getElementById("ma-rem-banner-btn").addEventListener("click", () => {
    MA.enableReminders();
    b.remove();
  });
};

MA.initReminderPrompt = function () {
  if (MA.remindersOn()) return; // already enabled — never nag
  const last = +(localStorage.getItem("ma_rem_prompt_ts") || 0);
  // Show shortly after load if it's been >4h (or never shown).
  if (Date.now() - last > FOUR_HOURS) {
    setTimeout(() => MA._showReminderPrompt(), 2500);
  }
  // And re-offer every 4 hours while the user stays on the site.
  clearInterval(MA._remPromptTimer);
  MA._remPromptTimer = setInterval(() => {
    if (!MA.remindersOn()) MA._showReminderPrompt();
  }, FOUR_HOURS);
};

// ---------- PWA ----------
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
}

// ---------- Boot ----------
MA.boot = async function (activeKey) {
  if (!MA.token && !isAuthPage()) { location.href = "/login.html"; return false; }
  if (MA.token && !isAuthPage()) {
    const me = await MA.loadMe();
    if (!me) { location.href = "/login.html"; return false; }
  }
  if (!isAuthPage()) {
    MA.renderNav(activeKey);
    MA.initChat();
    MA.initAlarm();
    // Reminders are opt-in. If already enabled, run the loop; otherwise the
    // 4-hour prompt invites the user to turn them on.
    if (MA.remindersOn()) MA.startReminderLoop();
    MA.initReminderPrompt();
    // On the pages where reminders actually matter, show a discoverable
    // banner if they are still off so the user knows alarms won't fire.
    if (!MA.remindersOn() && (activeKey === "meds" || activeKey === "appts")) {
      MA._injectRemindersBanner();
    }
    document.addEventListener("ma:lang", () => { MA.renderNav(activeKey); });
    // gentle entrance animation for main content (opacity-only — must not
    // leave a transform on <main>, or fixed modals would be trapped inside it)
    const main = document.querySelector("main");
    if (main) main.classList.add("ma-fade-main");
  } else {
    // Auth pages (login) have no nav, but still need working language buttons.
    MA.applyI18n();
    document.querySelectorAll(".ma-lang-btn").forEach((b) =>
      b.addEventListener("click", () => MA.setLang(b.dataset.lang)));
    document.addEventListener("ma:lang", MA.applyI18n);
  }
  return true;
};
