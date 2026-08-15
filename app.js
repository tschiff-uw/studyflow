// StudyFlow front end — vanilla JS, no build step needed.

const HOUR_PX = 64;
const PX_PER_MIN = HOUR_PX / 60;
const DISPLAY_END = 24 * 60; // midnight

const state = {
  settings: null,
  commitments: [],
  tasks: [],
  blocks: [],
  today: null,
  weekStart: null, // Date, Monday 00:00 local
};

// ---------------------------------------------------------------- helpers
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function isoDate(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function startOfWeek(d) {
  const date = new Date(d);
  const jsDow = date.getDay(); // 0 = Sunday
  const diffToMonday = jsDow === 0 ? -6 : 1 - jsDow;
  date.setDate(date.getDate() + diffToMonday);
  date.setHours(0, 0, 0, 0);
  return date;
}

function addDays(d, n) {
  const nd = new Date(d);
  nd.setDate(nd.getDate() + n);
  return nd;
}

function fmtMinutesLabel(totalMin) {
  const h = Math.floor(totalMin / 60);
  const ampm = h === 0 || h === 24 ? "12A" : h < 12 ? `${h}A` : h === 12 ? "12P" : `${h - 12}P`;
  return ampm;
}

function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 2400);
}

async function api(path, method = "GET", body) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const data = await res.json();
      msg = data.description || data.message || msg;
    } catch (_) {}
    throw new Error(msg);
  }
  if (res.status === 204) return null;
  return res.json();
}

// ------------------------------------------------------------------- data
async function loadState() {
  const data = await api("/api/state");
  state.settings = data.settings;
  state.commitments = data.commitments;
  state.tasks = data.tasks;
  state.blocks = data.blocks;
  state.today = data.today;
}

async function regenerateSchedule(silent) {
  const btn = $("#btn-regenerate");
  const original = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<svg class="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.64-6.36" stroke-linecap="round"/></svg> Building…`;
  try {
    const res = await api("/api/schedule/regenerate", "POST");
    state.blocks = res.blocks;
    state.atRiskIds = new Set(res.at_risk_task_ids);
    if (!silent) toast("Schedule rebuilt around your commitments ✓");
  } catch (e) {
    toast("Couldn't build schedule: " + e.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = original;
    renderAll();
  }
}

// ------------------------------------------------------------------ render
function renderAll() {
  renderStats();
  renderTasks();
  renderCommitments();
  renderSettingsForm();
  renderCalendar();
}

function renderStats() {
  const weekDates = [...Array(7)].map((_, i) => addDays(state.weekStart, i));
  const weekIsoSet = new Set(weekDates.map(isoDate));
  const weekMinutes = state.blocks
    .filter((b) => weekIsoSet.has(b.date))
    .reduce((sum, b) => {
      const [sh, sm] = b.start_time.split(":").map(Number);
      const [eh, em] = b.end_time.split(":").map(Number);
      return sum + (eh * 60 + em - (sh * 60 + sm));
    }, 0);

  const dueThisWeek = state.tasks.filter(
    (t) => !t.done && weekIsoSet.has(t.due_date)
  ).length;

  const atRisk = state.tasks.filter((t) => !t.done && t.at_risk).length;

  const stats = [
    { label: "Study hrs this wk", value: (weekMinutes / 60).toFixed(1), tone: "bg-indigo-50 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300" },
    { label: "Due this wk", value: dueThisWeek, tone: "bg-sky-50 dark:bg-sky-950/50 text-sky-700 dark:text-sky-300" },
    { label: "At risk", value: atRisk, tone: atRisk > 0 ? "bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300" : "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300" },
  ];

  $("#stats-row").innerHTML = stats
    .map(
      (s) => `<div class="stat-card ${s.tone}">
        <div class="text-lg font-bold leading-none">${s.value}</div>
        <div class="text-[10px] mt-1 font-medium opacity-80">${s.label}</div>
      </div>`
    )
    .join("");

  const banner = $("#at-risk-banner");
  if (atRisk > 0) {
    banner.classList.remove("hidden");
    banner.innerHTML = `⚠️ ${atRisk} assignment${atRisk > 1 ? "s" : ""} can't fully fit before their due date with your current free time. Consider raising your daily study cap or starting earlier.`;
  } else {
    banner.classList.add("hidden");
  }
}

function priorityPill(p) {
  const map = {
    high: "bg-rose-100 text-rose-700 dark:bg-rose-900/50 dark:text-rose-300",
    medium: "bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-300",
    low: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-300",
  };
  return `<span class="text-[10px] font-semibold px-1.5 py-0.5 rounded ${map[p] || map.medium}">${p}</span>`;
}

function dueBadge(dueIso, done) {
  if (done) return `<span class="text-[10px] text-slate-400">done</span>`;
  const today = state.today;
  const days = Math.round((new Date(dueIso) - new Date(today)) / 86400000);
  let cls = "text-slate-500 dark:text-slate-400";
  let label = dueIso.slice(5);
  if (days < 0) { cls = "text-rose-600 dark:text-rose-400 font-semibold"; label = "overdue"; }
  else if (days === 0) { cls = "text-rose-600 dark:text-rose-400 font-semibold"; label = "today"; }
  else if (days === 1) { cls = "text-amber-600 dark:text-amber-400 font-semibold"; label = "tomorrow"; }
  else if (days <= 3) { cls = "text-amber-600 dark:text-amber-400"; }
  return `<span class="text-[10px] ${cls}">due ${label}</span>`;
}

function renderTasks() {
  const list = $("#task-list");
  if (state.tasks.length === 0) {
    list.innerHTML = `<p class="text-xs text-slate-400 italic">No assignments yet — add one to get started.</p>`;
    return;
  }
  const sorted = [...state.tasks].sort((a, b) => {
    if (a.done !== b.done) return a.done ? 1 : -1;
    return a.due_date.localeCompare(b.due_date);
  });
  list.innerHTML = sorted
    .map((t) => {
      const pct = Math.min(100, Math.round((t.scheduled_minutes / t.est_minutes) * 100)) || 0;
      return `<div class="task-card group border border-slate-200 dark:border-slate-800 rounded-lg p-2.5 hover:border-indigo-300 dark:hover:border-indigo-700 cursor-pointer fade-in ${t.done ? "opacity-50" : ""}" data-task-id="${t.id}">
        <div class="flex items-start gap-2">
          <input type="checkbox" data-toggle-done="${t.id}" ${t.done ? "checked" : ""} class="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500" />
          <div class="flex-1 min-w-0">
            <div class="flex items-center justify-between gap-1">
              <p class="text-sm font-medium truncate ${t.done ? "line-through" : ""}">${escapeHtml(t.title)}</p>
              ${priorityPill(t.priority)}
            </div>
            <div class="flex items-center justify-between mt-0.5">
              <span class="text-[10px] text-slate-400 truncate">${escapeHtml(t.course || "")}</span>
              ${dueBadge(t.due_date, t.done)}
            </div>
            ${!t.done ? `<div class="h-1 bg-slate-100 dark:bg-slate-800 rounded-full mt-1.5 overflow-hidden">
              <div class="h-full ${t.at_risk ? "bg-rose-500" : "bg-indigo-500"} rounded-full" style="width:${pct}%"></div>
            </div>` : ""}
          </div>
        </div>
      </div>`;
    })
    .join("");

  $$("[data-toggle-done]", list).forEach((cb) =>
    cb.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = e.target.dataset.toggleDone;
      await api(`/api/tasks/${id}`, "PUT", { done: e.target.checked });
      await loadState();
      await regenerateSchedule(true);
    })
  );
  $$(".task-card", list).forEach((card) =>
    card.addEventListener("click", (e) => {
      if (e.target.closest("[data-toggle-done]")) return;
      const t = state.tasks.find((x) => x.id === Number(card.dataset.taskId));
      openTaskModal(t);
    })
  );
}

function renderCommitments() {
  const list = $("#commitment-list");
  if (state.commitments.length === 0) {
    list.innerHTML = `<p class="text-xs text-slate-400 italic">No classes or shifts added yet.</p>`;
    return;
  }
  const dayAbbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const sorted = [...state.commitments].sort(
    (a, b) => a.day_of_week - b.day_of_week || a.start_time.localeCompare(b.start_time)
  );
  list.innerHTML = sorted
    .map(
      (c) => `<div class="commitment-row flex items-center gap-2 text-xs rounded-md px-2 py-1.5 hover:bg-slate-50 dark:hover:bg-slate-800/60 cursor-pointer fade-in" data-commitment-id="${c.id}">
        <span class="w-2 h-2 rounded-full shrink-0" style="background:${c.color}"></span>
        <span class="font-medium w-8 shrink-0">${dayAbbr[c.day_of_week]}</span>
        <span class="text-slate-400 shrink-0">${c.start_time}-${c.end_time}</span>
        <span class="truncate flex-1">${escapeHtml(c.title)}</span>
      </div>`
    )
    .join("");
  $$(".commitment-row", list).forEach((row) =>
    row.addEventListener("click", () => {
      const c = state.commitments.find((x) => x.id === Number(row.dataset.commitmentId));
      openCommitmentModal(c);
    })
  );
}

function renderSettingsForm() {
  const f = $("#settings-form");
  if (!state.settings) return;
  f.wake_time.value = state.settings.wake_time;
  f.sleep_time.value = state.settings.sleep_time;
  f.session_length.value = state.settings.session_length;
  f.break_length.value = state.settings.break_length;
  f.max_daily_study_minutes.value = state.settings.max_daily_study_minutes;
  f.horizon_days.value = state.settings.horizon_days;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

// --------------------------------------------------------------- calendar
function renderCalendar() {
  const wake = hhmmToMinutes(state.settings.wake_time);
  const displayStart = Math.max(0, Math.min(360, wake - 60));
  const totalMin = DISPLAY_END - displayStart;
  const totalPx = totalMin * PX_PER_MIN;

  const weekDates = [...Array(7)].map((_, i) => addDays(state.weekStart, i));
  $("#week-label").textContent = `${weekDates[0].toLocaleDateString(undefined, { month: "short", day: "numeric" })} – ${weekDates[6].toLocaleDateString(undefined, { month: "short", day: "numeric" })}`;

  const cal = $("#calendar");
  cal.style.setProperty("--hour-px", `${HOUR_PX}px`);

  let html = `<div class="cal-corner bg-white dark:bg-slate-900" style="grid-column:1;grid-row:1"></div>`;
  const dayAbbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  weekDates.forEach((d, i) => {
    const isToday = isoDate(d) === state.today;
    html += `<div class="cal-day-header ${isToday ? "text-indigo-600 dark:text-indigo-400" : ""}" style="grid-column:${i + 2};grid-row:1">
      <div class="text-[11px] font-medium">${dayAbbr[i]}</div>
      <div class="text-sm font-bold ${isToday ? "inline-flex items-center justify-center w-6 h-6 rounded-full bg-indigo-600 text-white" : ""}">${d.getDate()}</div>
    </div>`;
  });

  // hour labels column
  let hourLabelsHtml = `<div style="position:relative;height:${totalPx}px">`;
  for (let m = displayStart; m <= DISPLAY_END; m += 60) {
    const top = (m - displayStart) * PX_PER_MIN;
    hourLabelsHtml += `<div class="cal-hour-label" style="position:absolute;top:${top}px;right:6px;left:0">${fmtMinutesLabel(m)}</div>`;
  }
  hourLabelsHtml += `</div>`;
  html += `<div style="grid-column:1;grid-row:2" class="bg-white dark:bg-slate-900">${hourLabelsHtml}</div>`;

  weekDates.forEach((d, i) => {
    const iso = isoDate(d);
    const isToday = iso === state.today;
    const dow = i; // already Monday-indexed
    const dayCommitments = state.commitments.filter((c) => c.day_of_week === dow);
    const dayBlocks = state.blocks.filter((b) => b.date === iso);

    let colHtml = `<div class="cal-day-col ${isToday ? "is-today" : ""}" style="grid-column:${i + 2};grid-row:2;height:${totalPx}px">`;

    dayCommitments.forEach((c) => {
      const start = hhmmToMinutes(c.start_time);
      const end = hhmmToMinutes(c.end_time);
      const top = (start - displayStart) * PX_PER_MIN;
      const height = Math.max(16, (end - start) * PX_PER_MIN - 2);
      if (start < displayStart && end < displayStart) return;
      colHtml += `<div class="cal-block commitment-block" data-commitment-id="${c.id}" style="top:${top}px;height:${height}px;background:${c.color};color:white">
        <div class="cal-block-title">${escapeHtml(c.title)}</div>
        <div class="cal-block-meta">${c.start_time}–${c.end_time}</div>
      </div>`;
    });

    dayBlocks.forEach((b) => {
      const start = hhmmToMinutes(b.start_time);
      const end = hhmmToMinutes(b.end_time);
      const top = (start - displayStart) * PX_PER_MIN;
      const height = Math.max(16, (end - start) * PX_PER_MIN - 2);
      colHtml += `<div class="cal-block study-block priority-${b.priority}" data-task-id="${b.task_id}" style="top:${top}px;height:${height}px">
        <div class="cal-block-title">${escapeHtml(b.task_title)}</div>
        <div class="cal-block-meta">${escapeHtml(b.course || "")} · ${b.start_time}–${b.end_time}</div>
      </div>`;
    });

    if (isToday) {
      const now = new Date();
      const nowMin = now.getHours() * 60 + now.getMinutes();
      if (nowMin >= displayStart && nowMin <= DISPLAY_END) {
        const top = (nowMin - displayStart) * PX_PER_MIN;
        colHtml += `<div class="cal-now-line" style="top:${top}px"></div>`;
      }
    }

    colHtml += `</div>`;
    html += colHtml;
  });

  cal.innerHTML = html;

  $$(".commitment-block", cal).forEach((el) =>
    el.addEventListener("click", () => {
      const c = state.commitments.find((x) => x.id === Number(el.dataset.commitmentId));
      openCommitmentModal(c);
    })
  );
  $$(".study-block", cal).forEach((el) =>
    el.addEventListener("click", () => {
      const t = state.tasks.find((x) => x.id === Number(el.dataset.taskId));
      if (t) openTaskModal(t);
    })
  );
}

function hhmmToMinutes(hhmm) {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
}

// -------------------------------------------------------------------- UI
function openTaskModal(task) {
  const modal = $("#task-modal");
  const form = $("#task-form");
  form.reset();
  $("#task-modal-title").textContent = task ? "Edit assignment" : "Add assignment";
  $("#task-delete-btn").classList.toggle("hidden", !task);
  if (task) {
    form.id.value = task.id;
    form.title.value = task.title;
    form.course.value = task.course;
    form.due_date.value = task.due_date;
    form.est_hours.value = (task.est_minutes / 60).toFixed(2).replace(/\.00$/, "");
    form.priority.value = task.priority;
    form.notes.value = task.notes;
  } else {
    form.id.value = "";
    const d = new Date();
    d.setDate(d.getDate() + 7);
    form.due_date.value = isoDate(d);
  }
  modal.classList.remove("hidden");
  modal.classList.add("flex");
}

function openCommitmentModal(c) {
  const modal = $("#commitment-modal");
  const form = $("#commitment-form");
  form.reset();
  $("#commitment-modal-title").textContent = c ? "Edit commitment" : "Add commitment";
  $("#commitment-delete-btn").classList.toggle("hidden", !c);
  if (c) {
    form.id.value = c.id;
    form.title.value = c.title;
    form.category.value = c.category;
    form.day_of_week.value = c.day_of_week;
    form.start_time.value = c.start_time;
    form.end_time.value = c.end_time;
    form.location.value = c.location;
  } else {
    form.id.value = "";
  }
  modal.classList.remove("hidden");
  modal.classList.add("flex");
}

function closeModals() {
  ["#task-modal", "#commitment-modal"].forEach((sel) => {
    $(sel).classList.add("hidden");
    $(sel).classList.remove("flex");
  });
}

function applyDarkMode(on) {
  document.documentElement.classList.toggle("dark", on);
  $("#btn-dark").textContent = on ? "☀️" : "🌙";
  localStorage.setItem("studyflow-dark", on ? "1" : "0");
}

// ------------------------------------------------------------------ setup
async function init() {
  const savedDark = localStorage.getItem("studyflow-dark");
  await loadState();
  applyDarkMode(savedDark !== null ? savedDark === "1" : state.settings.dark_mode);
  state.weekStart = startOfWeek(new Date());
  renderAll();
  if (state.blocks.length === 0 && state.tasks.length > 0) {
    regenerateSchedule(true);
  }

  $("#btn-dark").addEventListener("click", () => applyDarkMode(!document.documentElement.classList.contains("dark")));
  $("#btn-regenerate").addEventListener("click", () => regenerateSchedule(false));
  $("#btn-regenerate-mobile").addEventListener("click", () => regenerateSchedule(false));

  $("#btn-prev-week").addEventListener("click", () => { state.weekStart = addDays(state.weekStart, -7); renderCalendar(); renderStats(); });
  $("#btn-next-week").addEventListener("click", () => { state.weekStart = addDays(state.weekStart, 7); renderCalendar(); renderStats(); });
  $("#btn-today").addEventListener("click", () => { state.weekStart = startOfWeek(new Date()); renderCalendar(); renderStats(); });

  $("#btn-add-task").addEventListener("click", () => openTaskModal(null));
  $("#btn-add-commitment").addEventListener("click", () => openCommitmentModal(null));
  $$("[data-close-modal]").forEach((b) => b.addEventListener("click", closeModals));
  [$("#task-modal"), $("#commitment-modal")].forEach((m) =>
    m.addEventListener("click", (e) => { if (e.target === m) closeModals(); })
  );

  $("#btn-toggle-settings").addEventListener("click", () => {
    const f = $("#settings-form");
    f.classList.toggle("hidden");
    $("#settings-chevron").style.transform = f.classList.contains("hidden") ? "" : "rotate(180deg)";
  });

  $("#btn-sidebar-toggle").addEventListener("click", () => {
    $("#sidebar").classList.toggle("-translate-x-full");
    $("#sidebar-overlay").classList.toggle("hidden");
  });
  $("#sidebar-overlay").addEventListener("click", () => {
    $("#sidebar").classList.add("-translate-x-full");
    $("#sidebar-overlay").classList.add("hidden");
  });

  $("#settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    const payload = {
      wake_time: f.wake_time.value,
      sleep_time: f.sleep_time.value,
      session_length: f.session_length.value,
      break_length: f.break_length.value,
      max_daily_study_minutes: f.max_daily_study_minutes.value,
      horizon_days: f.horizon_days.value,
    };
    state.settings = await api("/api/settings", "PUT", payload);
    toast("Preferences saved");
    await regenerateSchedule(true);
  });

  $("#task-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    const payload = {
      title: f.title.value,
      course: f.course.value,
      due_date: f.due_date.value,
      est_hours: f.est_hours.value,
      priority: f.priority.value,
      notes: f.notes.value,
    };
    try {
      if (f.id.value) {
        await api(`/api/tasks/${f.id.value}`, "PUT", payload);
      } else {
        await api("/api/tasks", "POST", payload);
      }
      closeModals();
      await loadState();
      await regenerateSchedule(true);
      toast("Assignment saved");
    } catch (err) {
      toast("Error: " + err.message);
    }
  });

  $("#task-delete-btn").addEventListener("click", async () => {
    const id = $("#task-form").id.value;
    if (!id) return;
    await api(`/api/tasks/${id}`, "DELETE");
    closeModals();
    await loadState();
    await regenerateSchedule(true);
    toast("Assignment deleted");
  });

  $("#commitment-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    const payload = {
      title: f.title.value,
      category: f.category.value,
      day_of_week: f.day_of_week.value,
      start_time: f.start_time.value,
      end_time: f.end_time.value,
      location: f.location.value,
    };
    try {
      if (f.id.value) {
        await api(`/api/commitments/${f.id.value}`, "PUT", payload);
      } else {
        await api("/api/commitments", "POST", payload);
      }
      closeModals();
      await loadState();
      await regenerateSchedule(true);
      toast("Commitment saved");
    } catch (err) {
      toast("Error: " + err.message);
    }
  });

  $("#commitment-delete-btn").addEventListener("click", async () => {
    const id = $("#commitment-form").id.value;
    if (!id) return;
    await api(`/api/commitments/${id}`, "DELETE");
    closeModals();
    await loadState();
    await regenerateSchedule(true);
    toast("Commitment deleted");
  });
}

document.addEventListener("DOMContentLoaded", init);
