// Mission control front end. Every number shown comes from the Python API (ui/server.py);
// this file only draws, animates and forwards the controls.
"use strict";
const $ = (s) => document.querySelector(s);
const RIVAL_BASE = { rival_type: "chaser", lair_mode: "random", patrol: false, memory_turns: 0, anti_loop: false };
const RIVAL_HINT = {
  none: "No rival: robot, slip, fuel and replanning only.",
  smart: "Same chaser + lair near our route, patrol, memory, cut-off, anti-loop.",
};
function rivalPreset(v) {
  if (v === "none") return { ...RIVAL_BASE, rival_type: "none" };
  return { ...RIVAL_BASE, ...S.inst.game.rival_upgrade };          // the smart chaser
}

const S = {
  tab: "sim", inst: null, plan: null, game: null, rival: null, llm: null,
  frame: 0, step: 0, frac: 0, playing: false, mode: "alphabeta", rivalType: "smart", logShown: -1,
};
let COL = {};

// ---------------------------------------------------------------- API
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
}
function controls() {
  return {
    slip: +$("#slip").value, capacity: +$("#capacity").value, depth: +$("#depth").value, seed: +$("#seed").value,
    twists: { fuel: $("#tw-fuel").checked, one_way: $("#tw-one_way").checked, heavy_cargo: $("#tw-heavy_cargo").checked },
    rival_type: S.rivalType, lair_mode: $("#lair-mode").value, patrol: $("#patrol").checked,
    memory_turns: +$("#memory").value, anti_loop: $("#anti-loop").checked, mode: S.mode, algo: $("#algo").value,
  };
}
function setStatus(t) { $("#status").textContent = t; }
let busyCount = 0;
function busy(on, text) {
  busyCount += on ? 1 : -1;
  $("#busy").hidden = busyCount <= 0;
  if (text) $("#busy-text").textContent = text;
  setStatus(busyCount > 0 ? "computing…" : "system ready");
}

// ---------------------------------------------------------------- theme
function readColors() {
  const cs = getComputedStyle(document.documentElement);
  for (const k of ["bg", "panel", "panel-2", "border", "text", "muted", "accent", "success", "warning", "danger", "violet",
    "t-road", "t-grass", "t-mud", "t-ford", "t-obstacle", "grid-line", "path", "trail", "rival", "station", "stop",
    "stop-done", "arrow", "island", "on-accent", "on-stop"]) COL[k] = cs.getPropertyValue("--" + k).trim();
}
function toggleTheme() {
  const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem("oel-theme", t); } catch (e) { /* private mode: theme just isn't remembered */ }
  readColors(); buildLegend(); drawAll();
}

// ---------------------------------------------------------------- init
async function init() {
  readColors();
  let inst;
  try { inst = await api("/api/instance"); } catch (e) { setStatus("cannot reach server: " + e.message); return; }
  S.inst = inst;
  $("#instance-sub").textContent = `instance ${inst.instance_id} · ${inst.n}×${inst.n} · ${inst.stops.length} stops`;
  $("#grid-title").textContent = `Grid city // ${inst.instance_id} · ${inst.n}×${inst.n}`;
  $("#group-chip").textContent = inst.members.map((m) => `${m[0]} · ${m[1]}`).join("  |  ");
  $("#stamp").textContent = inst.stamp;
  $("#llm-model").textContent = `(${inst.llm_model})`;
  $("#algo").innerHTML = inst.algos.map((a) => `<option>${a}</option>`).join("");
  $("#slip").value = inst.slip; $("#capacity").value = inst.capacity; $("#depth").value = inst.depth; $("#seed").value = 0;
  for (const k of ["fuel", "one_way", "heavy_cargo"]) $("#tw-" + k).checked = inst.twists[k];
  applyRival(rivalPreset("smart"));
  $("#llm-cached").innerHTML += inst.requests.filter((r) => r.cached)
    .map((r) => `<option value="${r.id}">#${r.id} ${escapeHtml(r.text)}</option>`).join("");
  updateSlipLabel(); buildLegend(); wire(); resize();
  const tab = location.hash.slice(1), q = new URLSearchParams(location.search);   // deep links: /?rival=smart&turn=40#rival
  if (["none", "smart"].includes(q.get("rival"))) applyRival(rivalPreset(q.get("rival")));
  if (["sim", "route", "rival", "llm"].includes(tab)) setTab(tab);
  await recompute(true);
  if (q.get("turn")) setIndex(+q.get("turn"));
}
function applyRival(r) {
  S.rivalType = r.rival_type;
  $("#lair-mode").value = r.lair_mode; $("#patrol").checked = !!r.patrol; $("#memory").value = r.memory_turns;
  $("#anti-loop").checked = !!r.anti_loop;
  for (const b of $("#rival-type").children) b.setAttribute("aria-pressed", b.dataset.v === r.rival_type);
  $("#rival-hint").textContent = RIVAL_HINT[r.rival_type] || "";
}

// ---------------------------------------------------------------- wiring
function wire() {
  for (const b of document.querySelectorAll(".tabs button")) b.onclick = () => setTab(b.dataset.tab);
  $("#theme-btn").onclick = toggleTheme;
  $("#mode").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    S.mode = b.dataset.v;
    for (const x of $("#mode").children) x.setAttribute("aria-pressed", x === b);
    schedule("game");
  };
  $("#rival-type").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    applyRival(rivalPreset(b.dataset.v));
    schedule("game");
  };
  for (const st of document.querySelectorAll(".stepper")) {
    const inp = st.querySelector("input");
    st.onclick = (e) => {
      const b = e.target.closest("button"); if (!b) return;
      inp.value = Math.min(+inp.max, Math.max(+inp.min, +inp.value + +b.dataset.d));
      inp.dispatchEvent(new Event("change"));
    };
  }
  $("#slip").oninput = () => { updateSlipLabel(); schedule("all"); };
  for (const id of ["#capacity", "#depth", "#tw-fuel", "#tw-one_way", "#tw-heavy_cargo"]) $(id).onchange = () => schedule("all");
  for (const id of ["#seed", "#lair-mode", "#patrol", "#memory", "#anti-loop"]) $(id).onchange = () => schedule("game");
  $("#algo").onchange = () => schedule("plan");
  $("#play").onclick = () => setPlaying(!S.playing);
  $("#step-btn").onclick = () => { setPlaying(false); advance(1); };
  $("#reset-btn").onclick = () => { setPlaying(false); setIndex(0); };
  $("#route-step").oninput = (e) => { setPlaying(false); S.step = +e.target.value; S.frac = 0; refresh(); };
  $("#llm-run").onclick = runLLM;
  $("#llm-cached").onchange = (e) => {
    const r = S.inst.requests.find((x) => String(x.id) === e.target.value);
    if (r) { $("#llm-text").value = r.text; $("#llm-offline").checked = true; }
  };
  const cv = $("#grid");
  cv.onmousemove = hover; cv.onmouseleave = () => { $("#tooltip").hidden = true; };
  new ResizeObserver((e) => {                               // react to WIDTH changes only
    const wd = Math.round(e[0].contentRect.width);
    if (wd !== lastW) { lastW = wd; resize(); }
  }).observe($("#canvas-wrap"));
  addEventListener("resize", () => { resize(); drawCharts(); });
  addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    if (e.key === " ") { e.preventDefault(); setPlaying(!S.playing); }
    if (e.key === "ArrowRight") { setPlaying(false); advance(1); }
    if (e.key === "ArrowLeft") { setPlaying(false); advance(-1); }
  });
}
function updateSlipLabel() { $("#slip-val").textContent = (+$("#slip").value).toFixed(2); }
function setTab(t) {
  S.tab = t; setPlaying(false);
  for (const b of document.querySelectorAll(".tabs button")) b.setAttribute("aria-selected", b.dataset.tab === t);
  for (const p of document.querySelectorAll(".panel")) p.hidden = p.dataset.panel !== t;
  $("#route-slider-row").hidden = t !== "route";
  if (t === "rival") scheduleRival();
  refresh();
}

// ---------------------------------------------------------------- recomputation (debounced)
let timer = null, pending = new Set(), seq = 0;
function schedule(what) {
  pending.add(what);
  clearTimeout(timer);
  timer = setTimeout(() => { const w = pending; pending = new Set(); recompute(w.has("all"), w); }, 350);
}
async function recompute(all, what = new Set()) {
  const id = ++seq, body = controls();
  setPlaying(false);
  const jobs = [];
  if (all || what.has("plan")) jobs.push(runPlan(body, id));
  if (all || what.has("game")) jobs.push(runGame(body, id));
  await Promise.all(jobs);
}
async function runPlan(body, id) {
  busy(true, `Running ${body.algo}…`);
  try {
    const p = await api("/api/plan", body);
    if (id !== seq) return;
    S.plan = p; S.step = 0; S.frac = 0;
    $("#route-step").max = p.path.length - 1; $("#route-step").value = 0;
  } catch (e) { S.plan = null; setStatus("plan failed: " + e.message); }
  finally { busy(false); refresh(); }
}
async function runGame(body, id) {
  busy(true, "Playing one game (run_game)…");
  try {
    const g = await api("/api/game", body);
    if (id !== seq) return;
    S.game = g.error ? null : g; S.gameError = g.error || null;
    S.frame = 0; S.frac = 0; S.logShown = -1;
    scheduleRival();
  } catch (e) { S.game = null; S.gameError = e.message; }
  finally { busy(false); refresh(); }
}
let rivalTimer = null, rivalSeq = 0;
function scheduleRival() {
  if (S.tab !== "rival" || !S.game || S.playing) return;
  if (!S.game.frames[S.frame].c) { S.rival = null; return; }          // no rival in this game: nothing to search
  clearTimeout(rivalTimer);
  rivalTimer = setTimeout(async () => {
    const id = ++rivalSeq, f = S.game.frames[S.frame];
    try {
      const r = await api("/api/rival", { ...controls(), frame: f });
      if (id === rivalSeq) { S.rival = { ...r, frame: S.frame }; refresh(); }
    } catch (e) { setStatus("rival analysis failed: " + e.message); }
  }, 250);
}

// ---------------------------------------------------------------- playback
function length() { return S.tab === "route" ? (S.plan ? S.plan.path.length : 0) : (S.game ? S.game.frames.length : 0); }
function index() { return S.tab === "route" ? S.step : S.frame; }
function setIndex(i) {
  i = Math.max(0, Math.min(length() - 1, i));
  if (S.tab === "route") { S.step = i; $("#route-step").value = i; } else S.frame = i;
  S.frac = 0; refresh(); scheduleRival();
}
function advance(d) { setIndex(index() + d); }
function setPlaying(on) {
  if (on && (S.tab === "llm" || length() < 2)) on = false;
  if (on && index() >= length() - 1) setIndex(0);
  S.playing = on;
  $("#play-label").textContent = on ? "❚❚ Pause" : "▶ Run";
  if (!on) { S.frac = 0; scheduleRival(); }
}
let last = 0;
function tick(t) {
  const dt = Math.min(100, t - (last || t)); last = t;
  if (S.playing) {
    S.frac += dt * +$("#speed").value / 420;
    if (S.frac >= 1) {
      if (index() >= length() - 2) { setIndex(length() - 1); setPlaying(false); }
      else { const i = index() + 1; if (S.tab === "route") { S.step = i; $("#route-step").value = i; } else S.frame = i; S.frac = 0; refresh(); }
    } else drawGrid();
  }
  requestAnimationFrame(tick);
}

// ---------------------------------------------------------------- refresh = stats + panels + grid
function refresh() { updateStats(); updatePanels(); drawAll(); }
function drawAll() { drawGrid(); drawCharts(); }
function fmt(n) { return n == null ? "–" : Number(n).toLocaleString(); }
function stat(i, label, value, cls = "") {
  $(`#s${i}-l`).textContent = label;
  const v = $(`#s${i}-v`); v.innerHTML = value; v.className = "stat-v " + cls;
}
function fuelCls(f, cap) { return f / cap < 0.2 ? "bad" : f / cap < 0.45 ? "warn" : "good"; }
function updateStats() {
  const inst = S.inst; if (!inst) return;
  const cap = +$("#capacity").value;
  if (S.tab === "route") {
    const p = S.plan, s = p && p.path[S.step];
    stat(1, "Path cost", p ? fmt(p.cost) : "–");
    stat(2, "Fuel at step", s ? `${s.fuel}<small> / ${cap}</small>` : "–", s ? fuelCls(s.fuel, cap) : "");
    stat(3, "Nodes expanded", p ? fmt(p.expanded) : "–");
    stat(4, "Step / moves", p ? `${S.step}<small> / ${p.moves ?? "–"}</small>` : "–");
  } else if (S.tab === "rival") {
    const r = S.rival, row = r && r.rows[r.rows.length - 1];
    stat(1, `Minimax d${row ? row.depth : "–"}`, row ? fmt(row.minimax) : "–");
    stat(2, "Alpha-Beta (ordered)", row ? fmt(row.ab_ordered) : "–", "good");
    stat(3, "Pruned", row ? `${(100 * (1 - row.ab_ordered / row.minimax)).toFixed(1)}%` : "–");
    const f = S.game && S.game.frames[S.frame];
    stat(4, "Rival mode", f ? f.rival : "–", f && /game|intercept|chasing/.test(f.rival) ? "bad" : "");
  } else if (S.tab === "llm") {
    const l = S.llm;
    const calls = l && l.calls ? l.calls : [];
    const secs = l && l.trace ? l.trace.reduce((a, s) => a + (s.seconds || 0), 0) : null;
    const plan = l && l.trace ? l.trace.flatMap((s) => s.actions).filter((a) => a.tool === "plan_route" && a.observation.status === "ok").pop() : null;
    stat(1, "Tool calls", l ? calls.length : "–");
    stat(2, "Rejected (validation)", l ? calls.filter((c) => c.status === "REJECTED by validation").length : "–", "warn");
    stat(3, "LLM time", secs == null ? "–" : `${secs.toFixed(1)}<small> s</small>`);
    stat(4, "Route cost", plan ? fmt(plan.observation.cost) : "–");
  } else {
    const f = S.game && S.game.frames[S.frame];
    stat(1, "Path cost", f ? fmt(f.cost) : "–");
    stat(2, "Fuel left", f ? `${f.fuel}<small> / ${cap}</small>` : "–", f ? fuelCls(f.fuel, cap) : "");
    stat(3, "Search nodes", f ? fmt(f.nodes) : "–");
    stat(4, "Slips / replans", f ? `${f.slips}<small> / ${f.replans}</small>` : "–", "warn");
  }
}
function updatePanels() {
  const chip = $("#frame-chip");
  if (S.tab === "route") chip.textContent = S.plan ? `step ${S.step} / ${S.plan.path.length - 1}` : "–";
  else if (S.tab === "llm") chip.textContent = S.llm && S.llm.route && S.llm.route.length ? "LLM route" : "no route yet";
  else chip.textContent = S.game ? `turn ${S.frame} / ${S.game.frames.length - 1}` : "–";
  if (S.tab === "sim") renderLog();
  if (S.tab === "route") renderPlanPanel();
  if (S.tab === "rival") renderRivalPanel();
}

// ---------------------------------------------------------------- simulation log
function renderLog() {
  const log = $("#log"), badge = $("#outcome-badge"), g = S.game;
  if (!g) {
    log.innerHTML = `<p class="note err">${escapeHtml(S.gameError || "no game yet")}</p>`;
    badge.textContent = "–"; badge.className = "badge"; return;
  }
  const atEnd = S.frame === g.frames.length - 1;
  badge.textContent = atEnd ? g.outcome.toUpperCase() : "LIVE";
  badge.className = "badge " + (atEnd ? g.outcome : "live");
  const visible = g.events.filter((e) => e[0] < S.frame || (atEnd && e[0] <= S.frame) || e[0] < 0);
  if (visible.length < S.logShown || S.logShown < 0) { log.innerHTML = ""; S.logShown = 0; }
  const html = visible.slice(S.logShown).map((e) => `<p class="${e[1]} new"><span class="t">[t=${Math.max(0, e[0])}]</span> <b>${e[1]}</b> ${escapeHtml(e[2])}</p>`).join("");
  if (html) {
    log.insertAdjacentHTML("beforeend", html);
    while (log.children.length > 250) log.firstChild.remove();
    log.scrollTop = log.scrollHeight;
  }
  S.logShown = visible.length;
}

// ---------------------------------------------------------------- route panel
function renderPlanPanel() {
  const p = S.plan, kv = $("#plan-kv"), note = $("#plan-note");
  if (!p) { kv.innerHTML = ""; note.textContent = "no plan"; return; }
  const s = p.path[S.step], n = S.inst.stops.length;
  const rows = [["Planner", $("#algo").value], ["Status", p.status], ["Path cost", fmt(p.cost)], ["Moves", fmt(p.moves)],
    ["Nodes expanded", fmt(p.expanded)], ["Runtime", `${p.runtime_ms} ms`], ["Peak memory", `${fmt(p.peak_kb)} KB`],
    ["Delivered at step", `${s.done.length} / ${n}`]];
  if ($("#tw-fuel").checked) rows.push(["Burn now", `${$("#tw-heavy_cargo").checked ? 1 + n - s.done.length : 1} / move`]);
  kv.innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${escapeHtml(String(v))}</dd>`).join("");
  note.textContent = p.message || "Runtime includes tracemalloc overhead (same for every planner).";
  note.className = "note" + (p.message ? " err" : "");
}

// ---------------------------------------------------------------- rival panel
function renderRivalPanel() {
  const g = S.game, kv = $("#rival-kv");
  if (!g) { kv.innerHTML = `<dt>Game</dt><dd>${escapeHtml(S.gameError || "–")}</dd>`; return; }
  const f = g.frames[S.frame];
  if (!f.c) {
    kv.innerHTML = `<dt>Rival</dt><dd>off (no rival in this game)</dd><dt>Back-and-forth (max)</dt><dd>${g.back_and_forth} turns</dd>`;
    $("#node-table").innerHTML = ""; $("#node-legend").innerHTML = ""; return;
  }
  const moved = g.frames.slice(0, S.frame + 1).reduce((a, x, i, arr) => a + (i && (x.c[0] !== arr[i - 1].c[0] || x.c[1] !== arr[i - 1].c[1])), 0);
  const rows = [["Type", "Chaser (smart)"],
    ["Mode now", f.rival], ["Position", cellTxt(f.c)], ["Lair", cellTxt(g.lair)],
    ["Distance to robot", S.rival && S.rival.frame === S.frame ? (S.rival.distance >= 99 ? "unreachable" : `${S.rival.distance} moves`) : "…"],
    ["Sight / game trigger", `${g.sight} / ${g.trigger} moves`], ["Search depth", `${g.depth} plies`],
    ["Island size", `${g.island.length} cells`], ["Patrol points", g.patrol.length ? g.patrol.map(cellTxt).join(" ") : "off"],
    ["Rival moves so far", moved], ["Anti-loop", g.anti_loop ? `on · ${g.loops_broken} loops broken, ${g.rival_holds} holds` : "off"],
    ["Back-and-forth (max)", `${g.back_and_forth} turns`]];
  kv.innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${escapeHtml(String(v))}</dd>`).join("");
  const r = S.rival, tbl = $("#node-table");
  $("#node-legend").innerHTML = [["Minimax", COL.muted], ["α-β, no ordering", COL.warning], ["α-β, our ordering", COL.accent]]
    .map(([l, c]) => `<span><i style="background:${c}"></i>${l}</span>`).join("");
  tbl.innerHTML = r ? `<tr><th>d</th><th>Minimax</th><th>α-β</th><th>α-β ord.</th><th>same</th></tr>` +
    r.rows.map((x) => `<tr><td>${x.depth}</td><td>${fmt(x.minimax)}</td><td>${fmt(x.ab_plain)}</td><td>${fmt(x.ab_ordered)}</td><td>${x.same ? "✓" : "✗"}</td></tr>`).join("") : "";
}
function cellTxt(c) { return `(${c[0]},${c[1]})`; }

// ---------------------------------------------------------------- LLM dispatcher
async function runLLM() {
  const text = $("#llm-text").value.trim(), out = $("#llm-trace");
  if (!text) { out.innerHTML = `<p class="err">Type a request first.</p>`; return; }
  $("#llm-run").disabled = true;
  out.innerHTML = `<p class="note">Sending to the dispatcher… (a new reply from Ollama can take ~25 s on CPU)</p>`;
  busy(true, "LLM dispatcher…");
  try {
    const r = await api("/api/llm", { ...controls(), text, validate: $("#llm-validate").checked, offline: $("#llm-offline").checked });
    S.llm = r;
    if (r.error) {
      const hint = r.offline_hint ? `<p class="note">Cached replies exist for ${S.inst.requests.filter((x) => x.cached).length} of the 20 benchmark requests: pick one in “Replay a cached request…” (it ticks “Cached replies only”).</p>` : "";
      out.innerHTML = `<p class="err">${escapeHtml(r.error)}</p>${hint}`;
    } else out.innerHTML = renderTrace(r);
  } catch (e) { out.innerHTML = `<p class="err">${escapeHtml(e.message)}</p>`; S.llm = null; }
  finally { $("#llm-run").disabled = false; busy(false); refresh(); }
}
function renderTrace(r) {
  return r.trace.map((s, i) => {
    const acts = s.actions.map((a) => {
      const o = a.observation, ok = !o.errors && o.status !== "infeasible" && o.feasible !== false;
      const info = o.errors ? o.errors.join("; ") : Object.entries(o).filter(([k]) => k !== "status").map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(", ");
      return `<div class="call"><b>${a.tool}</b>(${escapeHtml(JSON.stringify(a.args))})</div>
        <div class="obs"><span class="${ok ? "ok-s" : "bad-s"}">${escapeHtml(o.status || (o.feasible ? "feasible" : "not feasible"))}</span> ${escapeHtml(info)}</div>`;
    }).join("") || `<div class="obs">no tool call</div>`;
    return `<div class="step"><div class="card-h">Reply ${i + 1} <small>${s.seconds ?? 0} s</small></div>
      ${s.thought ? `<div class="thought">${escapeHtml(s.thought)}</div>` : ""}${acts}</div>`;
  }).join("");
}
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

// ---------------------------------------------------------------- grid drawing
const cv = $("#grid"), gx = cv.getContext("2d");
let size = 0;
let lastW = 0;
function resize() {
  // Square canvas sized from the available WIDTH, capped by the viewport height below the grid header.
  // Never from the wrap's height: content elsewhere (log, panels) must not be able to resize or move the grid.
  const w = $("#canvas-wrap"), dpr = devicePixelRatio || 1;
  const fixed = matchMedia("(min-width: 1181px) and (min-height: 640px)").matches;
  const top = w.getBoundingClientRect().top + scrollY;
  const cap = fixed ? innerHeight - top - 96 : innerHeight * 0.85;      // 96 = legend + card padding + footer
  size = Math.max(220, Math.floor(Math.min(w.clientWidth, cap)));
  cv.style.width = cv.style.height = size + "px";
  cv.width = cv.height = Math.round(size * dpr);
  gx.setTransform(dpr, 0, 0, dpr, 0, 0);
  drawGrid();
}
const TERR = ["t-road", "t-grass", "t-mud", "t-ford"];
function scene() {
  // What to show for the current tab: agent, rival, plan line, trail, delivered set, slip markers.
  const out = { agent: null, rival: null, plan: [], trail: [], rtrail: [], done: new Set(), slips: [], island: [], patrol: [] };
  const lerp = (p, q, t) => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
  if (S.tab === "route" && S.plan) {
    const P = S.plan.path, s = P[S.step], nx = P[Math.min(S.step + 1, P.length - 1)];
    out.plan = P.map((x) => x.a); out.agent = lerp(s.a, nx.a, S.playing ? S.frac : 0);
    out.trail = P.slice(0, S.step + 1).map((x) => x.a); s.done.forEach((d) => out.done.add(d));
  } else if (S.tab === "llm") {
    out.plan = (S.llm && S.llm.route) || []; out.agent = S.inst.start;
  } else if (S.game) {
    const F = S.game.frames, f = F[S.frame], nx = F[Math.min(S.frame + 1, F.length - 1)], t = S.playing ? S.frac : 0;
    out.agent = lerp(f.a, nx.a, t); out.rival = f.c && nx.c ? lerp(f.c, nx.c, t) : f.c; out.plan = f.plan;
    out.trail = F.slice(0, S.frame + 1).map((x) => x.a);
    out.rtrail = F.slice(Math.max(0, S.frame - 8), S.frame + 1).map((x) => x.c).filter(Boolean);
    f.done.forEach((d) => out.done.add(d));
    out.slips = S.game.slip_cells.filter((s) => s[0] < S.frame);
    if (S.tab === "rival") { out.island = S.game.island; out.patrol = S.game.patrol; }
  }
  return out;
}
function drawGrid() {
  const inst = S.inst; if (!inst || !size) return;
  const n = inst.n, cs = size / n, g = gx, sc = scene();
  const center = (c) => [c[1] * cs + cs / 2, c[0] * cs + cs / 2];
  g.clearRect(0, 0, size, size);
  g.fillStyle = COL["grid-line"]; g.fillRect(0, 0, size, size);
  const gap = Math.max(1, cs * 0.06);
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
    const v = inst.grid[r][c];
    g.fillStyle = v < 0 ? COL["t-obstacle"] : COL[TERR[v]];
    roundRect(g, c * cs + gap / 2, r * cs + gap / 2, cs - gap, cs - gap, cs * 0.12); g.fill();
    if (v < 0) {                                               // hatch: obstacles never look like empty gaps
      g.save(); g.clip(); g.strokeStyle = COL.border; g.lineWidth = 1;
      for (let k = -cs; k < cs; k += cs / 3) { g.beginPath(); g.moveTo(c * cs + k, r * cs + cs); g.lineTo(c * cs + k + cs, r * cs); g.stroke(); }
      g.restore();
    }
  }
  if (sc.island.length) {                                      // rival's island (Rival tab)
    g.strokeStyle = COL.island; g.lineWidth = 1.5; g.setLineDash([3, 3]);
    for (const [r, c] of sc.island) { roundRect(g, c * cs + 2, r * cs + 2, cs - 4, cs - 4, cs * 0.12); g.stroke(); }
    g.setLineDash([]);
  }
  if ($("#tw-one_way").checked) for (const [r, c, d] of inst.one_way) drawArrow(g, center([r, c]), d, cs);
  if ($("#tw-fuel").checked) for (const s of inst.stations) drawBolt(g, center(s), cs);
  // travelled trail (faint), then the planned path (dashed)
  polyline(g, sc.trail.map(center), COL.trail, Math.max(2, cs * 0.16), []);
  if (sc.plan.length > 1) polyline(g, sc.plan.map(center), COL.path, Math.max(1.5, cs * 0.08), [cs * 0.28, cs * 0.2]);
  for (const p of sc.patrol) { const [x, y] = center(p); g.strokeStyle = COL.island; g.lineWidth = 2; g.beginPath(); g.arc(x, y, cs * 0.3, 0, 7); g.stroke(); }
  // depot + stops
  const [dx, dy] = center(inst.start);
  g.strokeStyle = COL.accent; g.lineWidth = 2; roundRect(g, dx - cs * 0.38, dy - cs * 0.38, cs * 0.76, cs * 0.76, cs * 0.15); g.stroke();
  label(g, "D", dx, dy, cs, COL.accent);
  inst.stops.forEach((s, i) => {
    const [x, y] = center(s), done = sc.done.has(i);
    g.fillStyle = done ? COL["stop-done"] : COL.stop;
    roundRect(g, x - cs * 0.4, y - cs * 0.4, cs * 0.8, cs * 0.8, cs * 0.15); g.fill();
    label(g, done ? "✓" : "S" + (i + 1), x, y, cs, COL["on-stop"]);
  });
  for (const s of sc.slips) {                                   // slip markers at the cell actually reached
    const [x, y] = center(s[2]);
    g.fillStyle = COL.warning; g.beginPath(); g.arc(x + cs * 0.28, y - cs * 0.28, cs * 0.17, 0, 7); g.fill();
    label(g, "!", x + cs * 0.28, y - cs * 0.28, cs * 0.6, COL.bg);
  }
  if (sc.rtrail.length > 1) {                                    // rival trail: fading dots
    sc.rtrail.slice(0, -1).forEach((c, i, a) => {
      const [x, y] = center(c); g.globalAlpha = 0.25 + 0.6 * (i / a.length);
      g.fillStyle = COL.rival; g.beginPath(); g.arc(x, y, cs * 0.1, 0, 7); g.fill();
    });
    g.globalAlpha = 1;
  }
  if (sc.rival) {
    const [x, y] = center(sc.rival), k = cs * 0.36;
    g.fillStyle = COL.rival; g.strokeStyle = COL.panel; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, y - k); g.lineTo(x + k, y); g.lineTo(x, y + k); g.lineTo(x - k, y); g.closePath(); g.fill(); g.stroke();
  }
  if (sc.agent) {
    const [x, y] = center(sc.agent);
    g.fillStyle = COL.accent; g.strokeStyle = COL.panel; g.lineWidth = 2.5;
    g.beginPath(); g.arc(x, y, cs * 0.3, 0, 7); g.fill(); g.stroke();
  }
}
function roundRect(g, x, y, w, h, r) { g.beginPath(); g.roundRect ? g.roundRect(x, y, w, h, r) : g.rect(x, y, w, h); }
function polyline(g, pts, color, width, dash) {
  if (pts.length < 2) return;
  g.strokeStyle = color; g.lineWidth = width; g.lineJoin = g.lineCap = "round"; g.setLineDash(dash);
  g.beginPath(); g.moveTo(...pts[0]); for (const p of pts.slice(1)) g.lineTo(...p); g.stroke(); g.setLineDash([]);
}
function label(g, t, x, y, cs, color) {
  g.fillStyle = color; g.font = `700 ${Math.max(8, cs * 0.36)}px ${getComputedStyle(document.body).fontFamily}`;
  g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(t, x, y + 0.5);
}
function drawArrow(g, [x, y], d, cs) {
  const ang = { E: 0, S: Math.PI / 2, W: Math.PI, N: -Math.PI / 2 }[d], k = cs * 0.2;
  g.save(); g.translate(x, y); g.rotate(ang); g.strokeStyle = COL.arrow; g.lineWidth = Math.max(1.2, cs * 0.07);
  g.beginPath(); g.moveTo(-k * 0.6, -k); g.lineTo(k * 0.6, 0); g.lineTo(-k * 0.6, k); g.stroke(); g.restore();
}
function drawBolt(g, [x, y], cs) {
  const k = cs * 0.34;
  g.fillStyle = COL.station; g.beginPath();
  g.moveTo(x + k * 0.15, y - k); g.lineTo(x - k * 0.5, y + k * 0.1); g.lineTo(x - k * 0.02, y + k * 0.1);
  g.lineTo(x - k * 0.15, y + k); g.lineTo(x + k * 0.5, y - k * 0.1); g.lineTo(x + k * 0.02, y - k * 0.1); g.closePath();
  g.strokeStyle = COL.panel; g.lineWidth = 2; g.lineJoin = "round"; g.stroke(); g.fill();
}
function hover(e) {
  const inst = S.inst; if (!inst) return;
  const rect = cv.getBoundingClientRect(), cs = rect.width / inst.n;
  const c = Math.floor((e.clientX - rect.left) / cs), r = Math.floor((e.clientY - rect.top) / cs);
  if (r < 0 || c < 0 || r >= inst.n || c >= inst.n) return;
  const v = inst.grid[r][c], terr = v < 0 ? "Obstacle" : inst.terrain[v][0].toUpperCase() + inst.terrain[v].slice(1);
  let txt = `(${r}, ${c}) · ${terr}` + (v < 0 ? "" : ` · cost ${inst.terrain_cost[inst.terrain[v]]}`);
  const si = inst.stops.findIndex((s) => s[0] === r && s[1] === c);
  if (si >= 0) txt += ` · stop S${si + 1}`;
  if (inst.start[0] === r && inst.start[1] === c) txt += " · depot";
  if ($("#tw-fuel").checked && inst.stations.some((s) => s[0] === r && s[1] === c)) txt += " · charging station";
  const ow = $("#tw-one_way").checked && inst.one_way.find((o) => o[0] === r && o[1] === c);
  if (ow) txt += ` · one-way ${ow[2]}`;
  $("#hover-chip").textContent = txt;
  const tip = $("#tooltip"); tip.textContent = txt; tip.hidden = false;
  tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, e.clientX + 14) + "px"; tip.style.top = (e.clientY + 14) + "px";
}

// ---------------------------------------------------------------- legend + charts
function buildLegend() {
  const items = [["D", "Depot", "outline"], ["stop", "Delivery stop"], ["stop-done", "Delivered"], ["station", "Charging station"],
    ["t-road", "Road"], ["t-grass", "Grass"], ["t-mud", "Mud"], ["t-ford", "Ford"], ["t-obstacle", "Obstacle"],
    ["accent", "Agent", "round"], ["rival", "Rival", "diamond"], ["line", "Planned path"], ["dots", "Rival trail"],
    ["warning", "Slip", "round"], ["arrow", "One-way ›"]];
  $("#legend").innerHTML = items.map(([k, l, shape]) => {
    if (k === "line" || k === "dots") return `<span><i class="${k}"></i>${l}</span>`;
    const style = shape === "outline" ? `border:2px solid ${COL.accent}` : `background:${COL[k]}` + (shape === "round" ? ";border-radius:50%" : shape === "diamond" ? ";transform:rotate(45deg) scale(.8)" : "");
    return `<span><i style="${style}"></i>${l}</span>`;
  }).join("");
}
function setupChart(canvas) {
  const dpr = devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w) return null;
  canvas.width = w * dpr; canvas.height = h * dpr;
  const g = canvas.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
  g.font = `11px ${getComputedStyle(document.body).fontFamily}`;
  return { g, w, h };
}
function drawCharts() {
  if (S.tab === "route") drawFuelChart();
  if (S.tab === "rival") drawNodeChart();
}
function drawFuelChart() {
  const c = setupChart($("#fuel-chart")); if (!c || !S.plan) return;
  const { g, w, h } = c, P = S.plan.path, cap = +$("#capacity").value, L = 34, B = 20, T = 8, R = 8;
  const X = (i) => L + (w - L - R) * i / Math.max(1, P.length - 1), Y = (f) => T + (h - T - B) * (1 - f / cap);
  g.strokeStyle = COL.border; g.fillStyle = COL.muted; g.lineWidth = 1; g.textAlign = "right"; g.textBaseline = "middle";
  for (const f of [0, cap / 2, cap]) { g.beginPath(); g.moveTo(L, Y(f)); g.lineTo(w - R, Y(f)); g.stroke(); g.fillText(Math.round(f), L - 5, Y(f)); }
  g.textAlign = "center"; g.textBaseline = "top"; g.fillText("move", (L + w) / 2, h - B + 5);
  if (!$("#tw-fuel").checked) { g.fillText("fuel twist is off", (L + w) / 2, h / 2); return; }
  g.beginPath(); P.forEach((s, i) => (i ? g.lineTo(X(i), Y(s.fuel)) : g.moveTo(X(i), Y(s.fuel))));
  g.strokeStyle = COL.accent; g.lineWidth = 2; g.stroke();
  g.lineTo(X(P.length - 1), Y(0)); g.lineTo(X(0), Y(0)); g.closePath();
  g.globalAlpha = 0.12; g.fillStyle = COL.accent; g.fill(); g.globalAlpha = 1;
  const x = X(S.step), y = Y(P[S.step].fuel);
  g.strokeStyle = COL.muted; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x, T); g.lineTo(x, h - B); g.stroke(); g.setLineDash([]);
  g.fillStyle = COL.accent; g.strokeStyle = COL.panel; g.lineWidth = 2; g.beginPath(); g.arc(x, y, 4.5, 0, 7); g.fill(); g.stroke();
}
function drawNodeChart() {
  const c = setupChart($("#node-chart")); if (!c) return;
  const { g, w, h } = c, r = S.rival;
  if (!r) { g.fillStyle = COL.muted; g.textAlign = "center"; g.fillText("pause on a turn to analyse it", w / 2, h / 2); return; }
  const L = 34, B = 20, T = 8, R = 6, max = Math.max(...r.rows.map((x) => x.minimax)), lmax = Math.log10(Math.max(10, max));
  const Y = (v) => T + (h - T - B) * (1 - Math.log10(Math.max(1, v)) / lmax);
  g.strokeStyle = COL.border; g.fillStyle = COL.muted; g.textAlign = "right"; g.textBaseline = "middle";
  for (let e = 0; e <= Math.ceil(lmax); e++) { if (10 ** e > max * 1.01 && e) break; g.beginPath(); g.moveTo(L, Y(10 ** e)); g.lineTo(w - R, Y(10 ** e)); g.stroke(); g.fillText(fmt(10 ** e), L - 5, Y(10 ** e)); }
  const gw = (w - L - R) / r.rows.length, bw = Math.min(14, gw / 4);
  r.rows.forEach((x, i) => {
    [[x.minimax, COL.muted], [x.ab_plain, COL.warning], [x.ab_ordered, COL.accent]].forEach(([v, col], j) => {
      const bx = L + gw * i + gw / 2 + (j - 1.5) * (bw + 2);
      g.fillStyle = col; g.fillRect(bx, Y(v), bw, h - B - Y(v));
    });
    g.fillStyle = COL.muted; g.textAlign = "center"; g.textBaseline = "top"; g.fillText("d" + x.depth, L + gw * i + gw / 2, h - B + 5);
  });
}

requestAnimationFrame(tick);
init();
