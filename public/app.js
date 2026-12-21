/* Fitagent frontend: vanilla JS, no build step. Talks to the FastAPI backend under /api. */
(() => {
  "use strict";

  const root = document.getElementById("app");
  const state = {
    user: null, features: {}, view: "overview", authTab: "login",
    dash: null, month: null, recIndex: 0,
    settings: null, reports: null, progress: null, coachAnswer: "", busy: false,
  };

  /* ---------- helpers ---------- */
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pad = (n) => String(n).padStart(2, "0");
  const isoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const todayISO = () => isoDate(new Date());
  const parseISO = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
  const fmtDate = (iso) => parseISO(iso).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  const fmtMonth = (y, m) => new Date(y, m, 1).toLocaleDateString(undefined, { month: "long", year: "numeric" });
  const KG_TO_LB = 2.2046226218;
  const units = () => (state.dash?.settings?.preferred_units || state.settings?.settings?.preferred_units || "lb");
  const weight = (kg, u = units(), decimals = 0) => {
    const v = u === "lb" ? kg * KG_TO_LB : kg;
    return v.toLocaleString(undefined, { maximumFractionDigits: decimals });
  };
  const num = (n) => Number(n || 0).toLocaleString();

  const ICON = {
    gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h0a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
    left: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>',
    right: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>',
    overview: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/></svg>',
    reports: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/></svg>',
    progress: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></svg>',
    coach: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg>',
  };

  function toast(message, isError = false) {
    const el = document.createElement("div");
    el.className = "toast" + (isError ? " error" : "");
    el.textContent = message;
    document.getElementById("toasts").appendChild(el);
    setTimeout(() => el.remove(), isError ? 6000 : 3500);
  }

  async function api(path, { method = "GET", body } = {}) {
    const res = await fetch(path, {
      method, credentials: "same-origin",
      headers: body !== undefined ? { "Content-Type": "application/json" } : {},
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    let data = null;
    try { data = await res.json(); } catch (_) { /* non-JSON response */ }
    if (!res.ok) {
      const err = new Error((data && data.error) || "Something went wrong. Please try again.");
      err.status = res.status;
      throw err;
    }
    return data;
  }

  /** Run an API call; on session expiry go back to the login screen. */
  async function guard(fn) {
    try { return await fn(); }
    catch (err) {
      if (err.status === 401) { state.user = null; renderAuth(); return undefined; }
      toast(err.message, true);
      return undefined;
    }
  }

  /* ---------- dot components ---------- */
  const dots = (total, on, cls = "") =>
    `<span class="dotrow ${cls}" aria-hidden="true">${Array.from({ length: total }, (_, i) => `<i class="dot${i < on ? " on" : ""}"></i>`).join("")}</span>`;

  function ringSVG(duration, average) {
    const N = 60, r = 88, c = 100;
    const scale = Math.max(120, Math.ceil(duration / 30) * 30);
    const filled = Math.round((duration / scale) * N);
    const avgIndex = average ? Math.min(N - 1, Math.round((average / scale) * N)) : -1;
    let out = "";
    for (let i = 0; i < N; i++) {
      const a = -Math.PI / 2 + (i / N) * Math.PI * 2;
      const x = (c + r * Math.cos(a)).toFixed(2), y = (c + r * Math.sin(a)).toFixed(2);
      if (i === avgIndex) out += `<circle cx="${x}" cy="${y}" r="5" fill="#111113"/>`;
      else out += `<circle cx="${x}" cy="${y}" r="${i < filled ? 3.2 : 2.4}" fill="${i < filled ? "#e25d3a" : "#d8d8dc"}"/>`;
    }
    return `<svg class="ring" viewBox="0 0 200 200" role="img" aria-label="Workout length ${duration} minutes">${out}</svg>`;
  }

  /* ---------- routing ---------- */
  function go(view) {
    state.view = view;
    if (location.hash !== "#/" + view) history.pushState(null, "", "#/" + view);
    render();
  }
  window.addEventListener("popstate", () => { state.view = viewFromHash(); render(); });
  const viewFromHash = () => {
    const v = location.hash.replace("#/", "");
    return ["overview", "reports", "progress", "coach", "settings"].includes(v) ? v : "overview";
  };

  /* ---------- auth ---------- */
  function renderAuth() {
    const login = state.authTab === "login";
    root.innerHTML = `
      <div class="auth-wrap"><div class="card auth">
        <div class="brand"><span class="brand-mark"><i></i></span>Fitagent</div>
        <p class="muted small">Your training, understood.</p>
        <div class="tabs" role="tablist">
          <button role="tab" aria-selected="${login}" data-tab="login">Log in</button>
          <button role="tab" aria-selected="${!login}" data-tab="signup">Create account</button>
        </div>
        <form id="auth-form" novalidate>
          ${login ? "" : `<div class="field"><label for="name">Display name</label><input id="name" type="text" autocomplete="name" required></div>`}
          <div class="field"><label for="email">Email</label><input id="email" type="email" autocomplete="email" required></div>
          <div class="field"><label for="password">Password</label>
            <input id="password" type="password" autocomplete="${login ? "current-password" : "new-password"}" required>
            ${login ? "" : `<span class="hint">At least 10 characters.</span>`}</div>
          ${login ? "" : `<div class="field"><label for="confirm">Confirm password</label><input id="confirm" type="password" autocomplete="new-password" required></div>`}
          <p class="err" id="auth-err" role="alert"></p>
          <button class="btn accent block" type="submit">${login ? "Log in" : "Create account"}</button>
        </form>
        ${login ? "" : `<p class="xs muted" style="margin-top:14px">This is a private beta. Please don't reuse a password from another site.</p>`}
      </div></div>`;
    root.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { state.authTab = b.dataset.tab; renderAuth(); }));
    root.querySelector("#auth-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const err = root.querySelector("#auth-err");
      const val = (id) => (root.querySelector("#" + id)?.value ?? "");
      if (!login && val("password") !== val("confirm")) { err.textContent = "Passwords do not match."; return; }
      const btn = e.target.querySelector("button[type=submit]");
      btn.disabled = true; err.textContent = "";
      try {
        const body = login ? { email: val("email"), password: val("password") }
                           : { name: val("name"), email: val("email"), password: val("password") };
        const data = await api(login ? "/api/auth/login" : "/api/auth/signup", { method: "POST", body });
        state.user = data.user;
        await boot();
      } catch (ex) { err.textContent = ex.message; btn.disabled = false; }
    });
  }

  /* ---------- shell ---------- */
  function shell(content) {
    const tabs = [["overview", "Overview", ICON.overview], ["reports", "Reports", ICON.reports], ["progress", "Progress", ICON.progress]];
    if (state.features.coach) tabs.push(["coach", "AI Coach", ICON.coach]);
    const cur = (v) => (state.view === v ? ' aria-current="page"' : "");
    root.innerHTML = `
      <div class="shell">
        <header class="topbar">
          <div class="brand"><span class="brand-mark"><i></i></span>Fitagent</div>
          <nav class="nav" aria-label="Main">${tabs.map(([v, l]) => `<button data-go="${v}"${cur(v)}>${l}</button>`).join("")}</nav>
          <span class="spacer"></span>
          <button class="settings-btn" data-go="settings"${cur("settings")} aria-label="Settings">${ICON.gear}<span>Settings</span></button>
        </header>
        <main id="main">${content}</main>
      </div>
      <nav class="mobile-nav" aria-label="Main">${tabs.map(([v, l, i]) => `<button data-go="${v}"${cur(v)}>${i}${l}</button>`).join("")}</nav>`;
    root.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => go(b.dataset.go)));
  }

  const loading = () => `<div class="loading"><div class="pulse"><i></i><i></i><i></i></div></div>`;

  async function render() {
    if (!state.user) return renderAuth();
    if (state.view === "overview") return renderOverview();
    if (state.view === "reports") return renderReports();
    if (state.view === "progress") return renderProgress();
    if (state.view === "coach" && state.features.coach) return renderCoach();
    if (state.view === "settings") return renderSettings();
    state.view = "overview"; return renderOverview();
  }

  /* ---------- overview ---------- */
  async function loadDashboard(workoutId) {
    const q = new URLSearchParams({ today: todayISO() });
    if (workoutId) q.set("workout_id", workoutId);
    const data = await guard(() => api("/api/dashboard?" + q));
    if (!data) return false;
    state.dash = data;
    state.recIndex = 0;
    if (data.selected) {
      const d = parseISO(data.selected.date);
      const t = new Date();
      const hasInThisMonth = Object.keys(data.workout_days).some((k) => k.startsWith(`${t.getFullYear()}-${pad(t.getMonth() + 1)}`));
      if (workoutId || !state.month) {
        state.month = workoutId || !hasInThisMonth ? { y: d.getFullYear(), m: d.getMonth() } : { y: t.getFullYear(), m: t.getMonth() };
      }
    } else if (!state.month) {
      const t = new Date(); state.month = { y: t.getFullYear(), m: t.getMonth() };
    }
    return true;
  }

  async function renderOverview() {
    shell(state.dash ? "" : loading());
    if (!state.dash && !(await loadDashboard())) return;
    const d = state.dash;
    const first = (state.user.name || "").split(" ")[0];
    const head = `<div class="page-head"><div><h1 class="page-title">${d.has_data ? `Hi ${esc(first)}` : `Welcome, ${esc(first)}`}</h1>
      <p class="page-sub">${d.has_data ? "Here is how your training is adding up." : "Let\u2019s get your workouts in."}</p></div>
      ${d.is_sample ? `<span class="pill accent">Sample data</span>` : ""}</div>`;
    shell(head + (d.has_data ? overviewGrid(d) : emptyState()));
    bindOverview();
  }

  function emptyState() {
    const art = `<div class="empty-art">${(() => {
      let s = '<div style="display:flex;gap:10px;align-items:flex-end">';
      [3, 5, 4, 7, 6, 8, 5].forEach((h) => { s += `<div style="display:flex;flex-direction:column-reverse;gap:6px">${Array.from({ length: 8 }, (_, i) => `<i class="dot${i < h ? " on" : ""}" style="width:10px;height:10px"></i>`).join("")}</div>`; });
      return s + "</div>";
    })()}</div>`;
    return `<div class="card empty span-12">
      <div><h2>Bring in your Hevy workouts</h2>
        <p>Export your data from Hevy (works on the free plan, no API key needed) and drop the file in. Fitagent turns it into your calendar, top lifts, muscle split and next-session recommendations.</p>
        <div class="row"><button class="btn accent" data-go="settings">Import a Hevy CSV</button>
        <button class="btn ghost" id="sample-btn">Try with sample data</button></div></div>${art}</div>`;
  }

  function overviewGrid(d) {
    const s = d.selected;
    return `<div class="grid">
      <section class="card span-8 order-hero hero-card" aria-label="Selected workout">${heroCard(d)}</section>
      <section class="card span-4 order-dur" aria-label="Workout length">${durationCard(d)}</section>
      <section class="card span-4 order-cal" aria-label="Workout calendar">${calendarCard(d)}</section>
      <section class="card span-4 order-best" aria-label="Top exercise">${bestCard(s)}</section>
      <section class="card span-4 order-mus" aria-label="Muscle groups">${musclesCard(s)}</section>
      <section class="card span-4 order-week" aria-label="This week">${weekCard(d)}</section>
      <section class="card span-8 reco reco-wrap order-reco" aria-label="Recommendation">${recoCard(d)}</section>
    </div>`;
  }

  function orderedIds(d) {
    return Object.keys(d.workout_days).sort().flatMap((k) => d.workout_days[k]);
  }

  function heroCard(d) {
    const s = d.selected;
    const ids = orderedIds(d), idx = ids.indexOf(s.id);
    const ex = s.exercises.slice(0, 8);
    const max = Math.max(...ex.map((e) => e.volume_kg), 1);
    const cols = ex.map((e) => {
      const fill = e.volume_kg > 0 ? Math.max(1, Math.round((e.volume_kg / max) * 8)) : 1;
      return `<div class="mosaic-col" title="${esc(e.title)}">${Array.from({ length: 8 }, (_, i) => `<i class="dot${i < fill ? " on" : ""}"></i>`).join("")}</div>`;
    }).join("");
    return `<div class="hero">
      <div class="mosaic" role="img" aria-label="Volume by exercise for this workout"><div class="mosaic-cols">${cols}</div>
        <div class="mosaic-cap">${s.exercise_count} EXERCISE${s.exercise_count === 1 ? "" : "S"} \u00b7 VOLUME</div></div>
      <div class="hero-body">
        <div><div class="card-label">${state.dash.selected.id === ids[ids.length - 1] ? "Latest workout" : "Selected workout"}
            <span class="pill">${idx + 1} of ${ids.length}</span></div>
          <h2 class="hero-title">${esc(s.title)}</h2><p class="hero-sub">${esc(fmtDate(s.date))}</p></div>
        <div class="stats">
          <div class="stat"><b>${num(s.working_sets)}</b><span>working sets</span></div>
          <div class="stat"><b>${weight(s.volume_kg)}</b><span>${units()} total volume</span></div>
          <div class="stat"><b>${s.exercise_count}</b><span>exercises</span></div>
        </div>
        <div class="stepper"><button class="round" data-step="${idx - 1}" ${idx <= 0 ? "disabled" : ""} aria-label="Previous workout">${ICON.left}</button>
          <button class="round dark" data-step="${idx + 1}" ${idx >= ids.length - 1 ? "disabled" : ""} aria-label="Next workout">${ICON.right}</button>
          <span class="xs muted">Step through your sessions</span></div>
      </div></div>`;
  }

  function durationCard(d) {
    const s = d.selected, avg = d.average_duration_minutes;
    let body;
    if (s.duration_minutes) {
      const diff = avg ? s.duration_minutes - avg : null;
      const note = diff === null ? "" : Math.abs(diff) < 3 ? "About your average" : `${Math.abs(diff)} min ${diff > 0 ? "longer" : "shorter"} than your average`;
      body = `<div class="ring-wrap">${ringSVG(s.duration_minutes, avg)}<div class="ring-center"><b>${s.duration_minutes}</b><span>minutes</span></div></div>
        <p class="small muted" style="text-align:center;margin-top:10px">${note}${avg ? ` <span class="xs">(avg ${avg} min <b style="color:#111113">\u25cf</b>)</span>` : ""}</p>`;
    } else {
      body = `<div class="ring-wrap" style="min-height:210px"><p class="muted small" style="text-align:center">No start and end time was recorded for this workout.</p></div>`;
    }
    return `<div class="card-label">Workout length</div>${body}`;
  }

  function calendarCard(d) {
    const { y, m } = state.month;
    const lead = (new Date(y, m, 1).getDay() + 6) % 7;
    const days = new Date(y, m + 1, 0).getDate();
    const today = d.today, selDate = d.selected.date, selId = d.selected.id;
    let cells = "MTWTFSS".split("").map((c) => `<span class="cal-dow">${c}</span>`).join("");
    for (let i = 0; i < lead; i++) cells += `<span class="day blank"></span>`;
    let count = 0;
    for (let n = 1; n <= days; n++) {
      const iso = `${y}-${pad(m + 1)}-${pad(n)}`;
      const ids = d.workout_days[iso];
      count += ids ? ids.length : 0;
      const cls = ["day", ids ? "done" : "", iso === today ? "today" : "", iso > today ? "future" : "", iso === selDate && ids ? "selected" : ""].join(" ");
      const label = ids ? `${fmtDate(iso)}: ${ids.length} workout${ids.length > 1 ? "s" : ""}` : fmtDate(iso);
      const pick = ids ? (ids.includes(selId) ? ids[(ids.indexOf(selId) + 1) % ids.length] : ids[ids.length - 1]) : "";
      cells += ids
        ? `<button class="${cls}" data-pick="${esc(pick)}" aria-label="${esc(label)}"><span>${n}</span></button>`
        : `<span class="${cls}" aria-label="${esc(label)}"><span>${n}</span></span>`;
    }
    return `<div class="card-label">Calendar<span class="pill">${count} workout${count === 1 ? "" : "s"}</span></div>
      <div class="cal-head"><span class="cal-title">${esc(fmtMonth(y, m))}</span>
        <button class="round" data-month="-1" aria-label="Previous month">${ICON.left}</button>
        <button class="round" data-month="1" aria-label="Next month">${ICON.right}</button></div>
      <div class="cal-grid">${cells}</div>
      <div class="legend"><span><i style="background:var(--accent)"></i>Workout done</span><span><i style="box-shadow:inset 0 0 0 1.5px var(--dark)"></i>Today</span></div>`;
  }

  function bestCard(s) {
    const b = s.best_exercise;
    if (!b) return `<div class="card-label">Top exercise</div><p class="muted small" style="margin-top:14px">No weighted sets were recorded in this workout, so there is no volume to rank.</p>`;
    return `<div class="card-label">Top exercise<span class="pill">by volume</span></div>
      <h3 class="best-name">${esc(b.title)}</h3>
      <div class="big">${weight(b.volume_kg)}<span class="unit">${units()}</span></div>
      <p class="small muted" style="margin-top:8px">${b.sets} sets \u00b7 ${b.total_reps} reps \u00b7 best set ${weight(b.top_set.weight_kg, units(), 1)} ${units()} \u00d7 ${b.top_set.reps}</p>
      <div class="best-meter"><span class="xs muted">${b.share_pct}% of this session\u2019s volume</span>${dots(20, Math.max(1, Math.round(b.share_pct / 5)))}</div>`;
  }

  const ABBR = { Chest: "CH", Back: "BK", Shoulders: "SH", Biceps: "BI", Triceps: "TR", Quads: "QD", Hamstrings: "HM", Glutes: "GL", Calves: "CF", Core: "CO", Other: "\u2022\u2022" };
  function musclesCard(s) {
    const rows = s.muscles.slice(0, 6);
    if (!rows.length) return `<div class="card-label">Muscle groups</div><p class="muted small" style="margin-top:14px">No sets to map yet.</p>`;
    const max = Math.max(...rows.map((r) => r.sets));
    const hasOther = s.muscles.some((m) => m.name === "Other");
    return `<div class="card-label">Muscle groups<span class="pill">sets</span></div>
      <div class="muscles">${rows.map((r, i) => `<div class="muscle${i === 0 ? " top" : ""}">
        <span class="icon">${ABBR[r.name] || "\u2022\u2022"}</span><b>${esc(r.name)}</b><span class="count">${r.sets}</span>
        ${dots(14, Math.max(1, Math.round((r.sets / max) * 14)), "tight")}</div>`).join("")}</div>
      ${hasOther ? `<p class="xs muted" style="margin-top:10px">\u201cOther\u201d are exercises we couldn\u2019t match to a muscle group yet.</p>` : ""}`;
  }

  function weekCard(d) {
    const w = d.week;
    return `<div class="card-label">This week<span class="pill ${w.sessions >= w.target ? "accent" : ""}">${w.sessions} of ${w.target} sessions</span></div>
      <div class="week">${w.days.map((day) => {
        const n = day.sets ? Math.min(8, Math.ceil(day.sets / 3)) : 0;
        const stack = n ? Array.from({ length: n }, () => `<i class="dot on"></i>`).join("") : `<i class="dot"></i><i class="dot"></i>`;
        return `<div class="wcol${day.is_today ? " today" : ""}" title="${esc(fmtDate(day.date))}: ${day.sets} sets"><div class="wstack">${stack}</div><small>${day.label}</small></div>`;
      }).join("")}</div>
      <p class="xs muted" style="margin-top:12px">Each dot is about 3 working sets.</p>`;
  }

  function recoCard(d) {
    const recs = d.recommendations;
    const r = recs[state.recIndex] || null;
    const body = r
      ? `<h3 class="reco-title">${esc(r.title)}</h3><p class="reco-text">${esc(r.explanation)}</p><div class="reco-action">${esc(r.action)}</div>`
      : `<h3 class="reco-title">Nothing to adjust yet</h3><p class="reco-text">Log a few more sessions with the same lifts and Fitagent will suggest when to add weight.</p>`;
    return `<div class="reco-art" aria-hidden="true"></div>
      <div class="card-label">Next session<span class="pill">${recs.length ? `${state.recIndex + 1} of ${recs.length}` : "recommendation"}</span></div>
      <div class="reco-body">${body}</div>
      <div class="reco-foot">
        <button class="round" data-rec="-1" ${state.recIndex <= 0 ? "disabled" : ""} aria-label="Previous recommendation">${ICON.left}</button>
        <button class="round" data-rec="1" ${state.recIndex >= recs.length - 1 ? "disabled" : ""} aria-label="Next recommendation">${ICON.right}</button>
        ${recs.length > 1 ? dots(Math.min(recs.length, 8), state.recIndex + 1, "tight") : ""}
        <span class="xs" style="color:#8f8f96;margin-left:auto">Based on ${esc(d.selected.title)}</span></div>`;
  }

  function bindOverview() {
    const d = state.dash;
    root.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", async () => { if (await loadDashboard(b.dataset.pick)) renderOverview(); }));
    root.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", async () => {
      const id = orderedIds(d)[Number(b.dataset.step)];
      if (id && (await loadDashboard(id))) renderOverview();
    }));
    root.querySelectorAll("[data-month]").forEach((b) => b.addEventListener("click", () => {
      const next = new Date(state.month.y, state.month.m + Number(b.dataset.month), 1);
      state.month = { y: next.getFullYear(), m: next.getMonth() };
      renderOverview();
    }));
    root.querySelectorAll("[data-rec]").forEach((b) => b.addEventListener("click", () => {
      state.recIndex = Math.max(0, Math.min(d.recommendations.length - 1, state.recIndex + Number(b.dataset.rec)));
      renderOverview();
    }));
    const sample = root.querySelector("#sample-btn");
    if (sample) sample.addEventListener("click", loadSample);
  }

  async function loadSample() {
    const res = await guard(() => api("/api/import/sample?today=" + todayISO(), { method: "POST" }));
    if (!res) return;
    state.dash = null; state.month = null; toast("Sample workouts loaded.");
    renderOverview();
  }

  /* ---------- settings ---------- */
  async function renderSettings() {
    shell(loading());
    const data = await guard(() => api("/api/settings"));
    if (!data) return;
    state.settings = data;
    const s = data.settings, h = data.hevy;
    const opt = (value, label, current) => `<option value="${value}"${value === current ? " selected" : ""}>${label}</option>`;
    shell(`
      <div class="page-head"><div><h1 class="page-title">Settings</h1><p class="page-sub">Import your workouts and tune your recommendations.</p></div></div>
      <div class="stack narrow">
        <section class="card" aria-labelledby="imp-h">
          <h2 class="section-title" id="imp-h">Import workouts</h2>
          <p class="section-sub">You have <b>${num(data.workouts_total)}</b> workout${data.workouts_total === 1 ? "" : "s"} in Fitagent. Works with the free Hevy plan \u2014 no API key needed.</p>
          <div class="drop" id="drop"><p>Drop your Hevy export here, or choose the file</p>
            <label class="btn accent" style="cursor:pointer">Choose CSV file<input id="csv-file" type="file" accept=".csv,text/csv" hidden></label></div>
          <ol class="steps"><li>Open Hevy and go to <b>Profile \u2192 Settings \u2192 Export &amp; Import Data</b>.</li>
            <li>Tap <b>Export workouts</b> and save the CSV file.</li><li>Upload it here. Re-importing later only adds new workouts.</li></ol>
          ${data.workouts_total === 0 ? `<div class="row" style="margin-top:14px"><button class="btn ghost" id="sample-btn">Or load sample data</button></div>` : ""}
        </section>

        <section class="card" aria-labelledby="pref-h">
          <h2 class="section-title" id="pref-h">Training preferences</h2>
          <p class="section-sub">These tune the recommendations on your overview.</p>
          <form id="pref-form">
            <div class="form-grid">
              <div class="field"><label for="goal">Primary goal</label><select id="goal">
                ${[["muscle_building", "Muscle building"], ["fat_loss", "Fat loss"], ["body_recomposition", "Body recomposition"], ["strength", "Strength"], ["general_fitness", "General fitness"]].map(([v, l]) => opt(v, l, s.fitness_goal)).join("")}</select></div>
              <div class="field"><label for="exp">Training experience</label><select id="exp">
                ${[["beginner", "Beginner"], ["intermediate", "Intermediate"], ["advanced", "Advanced"]].map(([v, l]) => opt(v, l, s.experience_level)).join("")}</select></div>
              <div class="field"><label for="units">Units</label><select id="units">${opt("lb", "Pounds (lb)", s.preferred_units)}${opt("kg", "Kilograms (kg)", s.preferred_units)}</select></div>
              <div class="field"><label for="days">Target training days per week</label><input id="days" type="number" min="1" max="7" value="${s.training_days}"></div>
              <div class="field"><label for="reps">Rep target before adding weight</label><input id="reps" type="number" min="1" max="30" value="${s.target_reps}"></div>
              <div class="field"><label for="inc">Weight increase (lb)</label><input id="inc" type="number" min="0.5" max="50" step="0.5" value="${s.increment_lb}"></div>
            </div>
            <p class="err" id="pref-err" role="alert"></p>
            <button class="btn" type="submit">Save preferences</button>
          </form>
        </section>

        <section class="card" aria-labelledby="hevy-h">
          <h2 class="section-title" id="hevy-h">Hevy Pro sync <span class="pill" style="margin-left:8px">optional</span></h2>
          <p class="section-sub">Only for Hevy Pro members. Hevy\u2019s API is a Pro feature, so free accounts should use the CSV import above.</p>
          <details class="opt" ${h.connected ? "open" : ""}><summary>${h.connected ? "Connected to Hevy" : "Connect with an API key"}</summary>
            ${h.connected ? `<p class="small muted" style="margin-bottom:12px">${h.last_synced_at ? "Last synced " + esc(new Date(h.last_synced_at).toLocaleString()) : "Not synced yet."}</p>
              <div class="row"><button class="btn accent" id="sync-btn">Sync now</button><button class="btn ghost" id="disconnect-btn">Disconnect</button></div>`
            : `<form id="hevy-form"><div class="field"><label for="hkey">Hevy API key</label><input id="hkey" type="password" autocomplete="off">
                <span class="hint">Find it in Hevy under Settings \u2192 Developer. It\u2019s encrypted before it\u2019s stored.</span></div>
              <p class="err" id="hevy-err" role="alert"></p><button class="btn" type="submit">Connect</button></form>`}
          </details>
        </section>

        <section class="card" aria-labelledby="acct-h">
          <h2 class="section-title" id="acct-h">Account</h2>
          <p class="section-sub">Signed in as <b>${esc(state.user.name)}</b> (${esc(state.user.email)}).</p>
          <div class="row"><button class="btn ghost" id="logout-btn">Log out</button>
            <button class="btn danger" id="clear-btn">Delete my workout data</button></div>
        </section>
      </div>`);
    bindSettings();
  }

  function bindSettings() {
    const file = root.querySelector("#csv-file"), drop = root.querySelector("#drop");
    async function upload(f) {
      if (!f) return;
      drop.querySelector("p").textContent = "Importing\u2026";
      const text = await f.text();
      const res = await guard(() => api("/api/import/csv", { method: "POST", body: { csv: text } }));
      if (!res) { renderSettings(); return; }
      state.dash = null; state.month = null;
      const extra = res.skipped_duplicates ? ` (${res.skipped_duplicates} already synced from Hevy were skipped)` : "";
      toast(res.new ? `Imported ${res.new} new workout${res.new === 1 ? "" : "s"}${extra}.` : "Nothing new \u2014 those workouts were already imported.");
      go("overview");
    }
    file.addEventListener("change", () => upload(file.files[0]));
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
    drop.addEventListener("drop", (e) => upload(e.dataTransfer.files[0]));

    const sample = root.querySelector("#sample-btn");
    if (sample) sample.addEventListener("click", async () => { await loadSample(); go("overview"); });

    root.querySelector("#pref-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const v = (id) => root.querySelector("#" + id).value;
      const res = await guard(() => api("/api/settings", { method: "PUT", body: {
        fitness_goal: v("goal"), experience_level: v("exp"), preferred_units: v("units"),
        training_days: Number(v("days")), target_reps: Number(v("reps")), increment_lb: Number(v("inc")) } }));
      if (res) { state.settings = res; state.dash = null; toast("Preferences saved."); }
    });

    const hevyForm = root.querySelector("#hevy-form");
    if (hevyForm) hevyForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const err = root.querySelector("#hevy-err"); err.textContent = "";
      try { await api("/api/hevy/connect", { method: "POST", body: { api_key: root.querySelector("#hkey").value } }); toast("Hevy connected."); renderSettings(); }
      catch (ex) { if (ex.status === 401) return guard(() => { throw ex; }); err.textContent = ex.message; }
    });
    const syncBtn = root.querySelector("#sync-btn");
    if (syncBtn) syncBtn.addEventListener("click", async () => {
      syncBtn.disabled = true; syncBtn.textContent = "Syncing\u2026";
      const res = await guard(() => api("/api/hevy/sync", { method: "POST" }));
      if (res) { state.dash = null; state.month = null; toast(`Synced. ${res.new} new workout${res.new === 1 ? "" : "s"}.`); }
      renderSettings();
    });
    const disc = root.querySelector("#disconnect-btn");
    if (disc) disc.addEventListener("click", async () => { if (await guard(() => api("/api/hevy", { method: "DELETE" }))) { toast("Hevy disconnected."); renderSettings(); } });

    root.querySelector("#logout-btn").addEventListener("click", logout);
    root.querySelector("#clear-btn").addEventListener("click", async () => {
      if (!confirm("Delete all your imported workouts and reports? Your account stays.")) return;
      if (await guard(() => api("/api/data", { method: "DELETE" }))) { state.dash = null; state.month = null; toast("Your workout data was deleted."); renderSettings(); }
    });
  }

  async function logout() {
    try { await api("/api/auth/logout", { method: "POST" }); } catch (_) { /* already logged out */ }
    Object.assign(state, { user: null, dash: null, month: null, settings: null, reports: null, progress: null, coachAnswer: "" });
    renderAuth();
  }

  /* ---------- reports ---------- */
  async function renderReports() {
    shell(loading());
    const data = await guard(() => api("/api/reports"));
    if (!data) return;
    const u = units();
    const chip = (label, value) => `<div class="chip"><b>${value}</b>${label}</div>`;
    const chips = (m) => [
      m.workouts !== undefined ? chip("workouts", m.workouts) : "",
      m.exercise_count !== undefined ? chip("exercises", m.exercise_count) : "",
      m.working_sets !== undefined ? chip("working sets", m.working_sets) : "",
      m.volume_kg !== undefined ? chip(`${u} volume`, weight(m.volume_kg, u)) : "",
      m.volume_change_percent != null ? chip("vs previous week", `${m.volume_change_percent > 0 ? "+" : ""}${m.volume_change_percent}%`) : "",
    ].join("");
    shell(`<div class="page-head"><div><h1 class="page-title">Reports</h1><p class="page-sub">Generated from your recorded workouts \u2014 no guesswork.</p></div>
        <button class="btn accent" id="weekly-btn">Generate weekly report</button></div>
      <div class="stack narrow">${data.reports.length ? data.reports.map((r, i) => `
        <details class="card report" ${i === 0 ? "open" : ""}><summary><div style="flex:1;min-width:0"><div class="card-label">${r.type === "weekly" ? "Weekly" : "Workout"}<span class="pill">${esc(new Date(r.created_at).toLocaleDateString())}</span></div>
          <h3 style="font-size:18px;margin-top:8px;letter-spacing:-.02em">${esc(r.title)}</h3></div></summary>
          <div class="report-body"><p style="line-height:1.5">${esc(r.summary)}</p><div class="chips">${chips(r.metrics)}</div>
            ${r.recommendations.map((x) => `<div class="rec"><b>${esc(x.title)}</b>${esc(x.explanation)} <span class="muted">${esc(x.action)}</span></div>`).join("")}
            ${r.limitations.map((l) => `<p class="xs muted">Note: ${esc(l)}</p>`).join("")}</div></details>`).join("")
        : `<div class="card"><p class="muted">No reports yet. Import workouts and one is created automatically, or generate a weekly report.</p></div>`}</div>`);
    root.querySelector("#weekly-btn").addEventListener("click", async () => {
      if (await guard(() => api("/api/reports/weekly", { method: "POST" }))) { toast("Weekly report generated."); renderReports(); }
    });
  }

  /* ---------- progress ---------- */
  function volumeChart(rows, u) {
    const W = 720, H = 220, L = 44, R = 12, T = 14, B = 28;
    const vals = rows.map((r) => (u === "lb" ? r.volume_lb : r.volume_kg));
    const max = Math.max(...vals, 1), min = 0;
    const x = (i) => L + (rows.length === 1 ? (W - L - R) / 2 : (i / (rows.length - 1)) * (W - L - R));
    const y = (v) => T + (1 - (v - min) / (max - min)) * (H - T - B);
    const path = vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
    const grid = [0, 0.5, 1].map((f) => { const v = max * f; return `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#ececf0"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${Math.round(v).toLocaleString()}</text>`; }).join("");
    const pts = vals.map((v, i) => `<circle cx="${x(i)}" cy="${y(v)}" r="${i === vals.length - 1 ? 5 : 3.2}" fill="${i === vals.length - 1 ? "#e25d3a" : "#111113"}"/>`).join("");
    return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Volume per workout over time">${grid}
      <path d="${path}" fill="none" stroke="#111113" stroke-width="1.5" stroke-linejoin="round" stroke-dasharray="1 5" stroke-linecap="round"/>${pts}
      <text x="${L}" y="${H - 6}">${esc(fmtDate(rows[0].date))}</text><text x="${W - R}" y="${H - 6}" text-anchor="end">${esc(fmtDate(rows[rows.length - 1].date))}</text></svg>`;
  }

  async function renderProgress() {
    shell(loading());
    const data = await guard(() => api("/api/progress"));
    if (!data) return;
    const u = data.preferred_units;
    const rows = data.workouts.filter((w) => w.date);
    if (!rows.length) { shell(`<div class="page-head"><h1 class="page-title">Progress</h1></div><div class="card narrow"><p class="muted">Import your workouts to see your progress.</p></div>`); return; }
    const recent = rows.slice(-25).reverse();
    shell(`<div class="page-head"><div><h1 class="page-title">Progress</h1><p class="page-sub">Total volume per workout (weight \u00d7 reps), in ${u}.</p></div></div>
      <div class="stack">
        <section class="card"><div class="card-label">Volume over time<span class="pill">${rows.length} workouts</span></div><div style="margin-top:14px">${volumeChart(rows, u)}</div>
          <p class="xs muted" style="margin-top:8px">Volume is recorded external load, not a direct measure of muscle growth.</p></section>
        <section class="card"><div class="card-label">Recent workouts</div>
          <table class="table" style="margin-top:8px"><thead><tr><th>Date</th><th>Workout</th><th class="num hide-sm">Sets</th><th class="num">Volume</th><th class="num hide-sm">Time</th></tr></thead>
          <tbody>${recent.map((w) => `<tr class="link" data-open="${esc(w.id)}" tabindex="0"><td>${esc(fmtDate(w.date))}</td><td>${esc(w.title)}</td><td class="num hide-sm">${w.working_sets}</td>
            <td class="num">${weight(w.volume_kg, u)} ${u}</td><td class="num hide-sm">${w.duration_minutes ? w.duration_minutes + " min" : "\u2014"}</td></tr>`).join("")}</tbody></table></section>
      </div>`);
    root.querySelectorAll("[data-open]").forEach((tr) => {
      const open = async () => { if (await loadDashboard(tr.dataset.open)) go("overview"); };
      tr.addEventListener("click", open);
      tr.addEventListener("keydown", (e) => { if (e.key === "Enter") open(); });
    });
  }

  /* ---------- AI coach ---------- */
  function renderCoach() {
    shell(`<div class="page-head"><div><h1 class="page-title">AI Coach</h1><p class="page-sub">Ask about your training. Answers use only your recorded data.</p></div></div>
      <div class="stack narrow"><section class="card"><form id="coach-form"><div class="field"><label for="q">What would you like to understand?</label>
        <textarea id="q" maxlength="1000" placeholder="e.g. Which lifts have stalled recently?"></textarea></div>
        <button class="btn accent" type="submit">Ask Fitagent</button></form></section>
        <section class="card" id="answer" ${state.coachAnswer ? "" : "hidden"}><div class="coach-answer">${esc(state.coachAnswer)}</div></section></div>`);
    root.querySelector("#coach-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = root.querySelector("#q").value.trim(); if (!q) return;
      const btn = e.target.querySelector("button"); btn.disabled = true; btn.textContent = "Thinking\u2026";
      const res = await guard(() => api("/api/coach", { method: "POST", body: { question: q } }));
      btn.disabled = false; btn.textContent = "Ask Fitagent";
      if (res) { state.coachAnswer = res.answer; const a = root.querySelector("#answer"); a.hidden = false; a.querySelector(".coach-answer").textContent = res.answer; }
    });
  }

  /* ---------- boot ---------- */
  async function boot() {
    state.view = viewFromHash();
    try {
      const me = await api("/api/me");
      state.user = me.user; state.features = me.features || {};
      render();
    } catch (err) {
      if (err.status === 401) renderAuth();
      else root.innerHTML = `<div class="auth-wrap"><div class="card auth"><p>We couldn\u2019t reach the server. Please refresh in a moment.</p></div></div>`;
    }
  }
  boot();
})();
