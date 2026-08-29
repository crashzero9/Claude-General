const state = {
  league: null,
  board: null,
  draft: null,
  roster: null,
  recs: null,
  news: null,
  reports: null,
  watches: [],
  strategy: null,
  compare: [],
  poll: null,
};

const $ = (sel) => document.querySelector(sel);
const viewEl = () => $("#view");

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

function fmt(n, d = 1) {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return Number(n).toFixed(d);
}

function posTag(pos) {
  const key = (pos || "").toLowerCase().replace("/", "");
  return `<span class="tag ${key}">${pos || ""}</span>`;
}

function when(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function setRail() {
  const lg = state.league;
  if (!lg) return;
  $("#rail-status").innerHTML = `${lg.name}<br>${lg.scoring.label} · ${lg.teams.length} teams`;
  $("#scoring-pill").textContent = lg.scoring.label;
  const d = lg.draft || {};
  const pill = $("#draft-pill");
  if (d.in_progress) {
    pill.textContent = "LIVE DRAFT";
    pill.classList.add("live");
  } else if (d.drafted) {
    pill.textContent = "Drafted";
    pill.classList.remove("live");
  } else {
    pill.textContent = `Draft ${when(d.date)}`;
    pill.classList.remove("live");
  }
}

function navTo(name) {
  document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === name));
}

function titles(name) {
  const map = {
    home: ["Command center", "League snapshot, odds, and the next move"],
    draft: ["Draft room", "Live ESPN board + FantasyPros-backed pick recs"],
    strategy: ["Predraft plan", "Round-by-round targets, sleepers, do-not-draft"],
    roster: ["Roster", "Your ESPN team, needs, and start/sit later"],
    waivers: ["Waivers & FA", "Claims carry locally, then to ESPN when you confirm"],
    intel: ["Player intel", "Each player is scored by stats, news, injury, matchup, and scout agents"],
    compare: ["Compare", "Side-by-side dossiers"],
    reports: ["Reports", "Printable draft kit and weekly brief"],
    news: ["News & injuries", "ESPN headlines and the full injury board"],
    settings: ["Settings", "Connection, Chrome extension, local agent path"],
  };
  const [t, s] = map[name] || ["Gridiron Intel", ""];
  $("#page-title").textContent = t;
  $("#page-sub").textContent = s;
}

async function loadCore() {
  const [league, recs, watches, strategy] = await Promise.all([
    api("/api/league"),
    api("/api/recommendations"),
    api("/api/watches"),
    api("/api/strategy"),
  ]);
  state.league = league;
  state.recs = recs;
  state.watches = watches.watches || [];
  state.strategy = strategy;
  setRail();
}

function playerRow(p, extra = "") {
  return `<tr class="clickable" data-pid="${p.player_id}">
    <td>${p.board_rank || p.consensus_rank || "—"}</td>
    <td><strong>${p.name}</strong><div class="muted">${p.team || ""} ${p.injury_status && p.injury_status !== "ACTIVE" ? "· " + p.injury_status : ""}</div></td>
    <td>${posTag(p.position)}</td>
    <td>${fmt(p.ecr, 0)}</td>
    <td>${fmt(p.projected, 1)}</td>
    <td>${fmt(p.vbd, 1)}</td>
    <td>${p.watched ? "★" : ""} ${extra}</td>
  </tr>`;
}

function tableWrap(rows) {
  return `<table>
    <thead><tr><th>#</th><th>Player</th><th>Pos</th><th>FP ECR</th><th>Proj</th><th>VBD</th><th></th></tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

async function renderHome() {
  await loadCore();
  const lg = state.league;
  const mine = lg.teams.find((t) => t.is_mine);
  const recs = state.recs;
  viewEl().innerHTML = `
    <div class="grid cols-3">
      <div class="card"><h2>League</h2><div class="stat">${lg.name}</div>
        <p class="muted">${lg.scoring.label} · ${lg.draft.type} · pick ${lg.draft.my_slot || "—"}</p>
        <div class="row"><span>Draft</span><strong>${when(lg.draft.date)}</strong></div>
        <div class="row"><span>Clock</span><strong>${lg.draft.seconds_per_pick || 90}s</strong></div>
        <div class="row"><span>Waivers</span><strong>${lg.acquisition.type}</strong></div>
      </div>
      <div class="card"><h2>My team</h2><div class="stat">${mine ? mine.name : "—"}</div>
        <p class="muted">${mine ? mine.wins + "-" + mine.losses : ""} · playoff odds ${mine ? mine.playoff_odds : "—"}%</p>
        <div class="row"><span>Need QB/RB/WR/TE</span><strong>${needLine(recs.need)}</strong></div>
      </div>
      <div class="card best" data-open-pid="${recs.best[0] ? recs.best[0].player_id : ""}"><h2>Best pick now</h2>
        ${recs.best[0] ? `<div class="stat">${recs.best[0].name}</div>
          <p>${posTag(recs.best[0].position)} ECR ${fmt(recs.best[0].ecr,0)} · VBD ${fmt(recs.best[0].vbd,1)}</p>
          <p class="muted">Click for full intel (stats, news, injury, matchup agents)</p>` : "<p>Board loading…</p>"}
        <ul class="why">${(recs.why || []).map((w) => `<li>${w}</li>`).join("")}</ul>
      </div>
    </div>
    <div class="grid cols-2" style="margin-top:14px">
      <div class="card"><h2>Playoff odds (prior)</h2>
        ${lg.teams.map((t) => `<div class="row"><span>${t.is_mine ? "<strong>"+t.name+"</strong>" : t.name}</span><strong>${fmt(t.playoff_odds,1)}%</strong></div>`).join("")}
      </div>
      <div class="card"><h2>Watchlist</h2>
        ${state.watches.length ? state.watches.map((w) => `<div class="row"><span>${w.name}</span><span class="muted">${w.position}</span></div>`).join("") : "<p class='muted'>Star players from the board to build a watchlist. Sync to ESPN from the player drawer.</p>"}
      </div>
    </div>`;
  bindPlayerClicks();
}

function needLine(need) {
  if (!need) return "—";
  const r = need.remaining || {};
  return `QB ${r.QB} · RB ${r.RB} · WR ${r.WR} · TE ${r.TE} · FLEX ${r.FLEX}`;
}

async function renderDraft() {
  const [draft, board] = await Promise.all([api("/api/draft"), api("/api/board")]);
  state.draft = draft;
  state.board = board;
  const on = draft.on_clock;
  viewEl().innerHTML = `
    <div class="grid cols-2">
      <div class="card ${draft.my_turn ? "best" : ""}">
        <h2>${draft.in_progress ? "On the clock" : "Draft not started"}</h2>
        <p class="muted">${draft.overview.type} · your slot ${draft.overview.my_slot} · ${draft.picks_until_mine ?? "—"} picks until you</p>
        <div class="stat">${on && on.player_id ? "Pick made" : on ? (on.team || "Team") + " · overall " + on.overall : "Waiting"}</div>
        <p>${draft.my_turn ? "YOUR PICK" : ""}</p>
        <h3>Recommended</h3>
        ${tableWrap((draft.recommendations.best || []).slice(0, 8).map((p, i) => playerRow({ ...p, board_rank: i + 1 }, fmt(p.pick_score,1))))}
      </div>
      <div class="card">
        <h2>Recent picks</h2>
        ${(draft.recent || []).slice().reverse().map((p) => `<div class="row"><span>R${p.round} ${p.player || "—"}</span><span class="muted">${p.team || ""}</span></div>`).join("") || "<p class='muted'>No picks yet. Board refreshes every 3s when the draft goes live.</p>"}
      </div>
    </div>
    <div class="card" style="margin-top:14px">
      <h2>Available board</h2>
      <div class="filters">
        <select id="pos-filter"><option>ALL</option><option>QB</option><option>RB</option><option>WR</option><option>TE</option><option>K</option><option>D/ST</option></select>
        <span class="muted">FantasyPros ${board.fantasypros?.scoring || ""} · ${board.fantasypros?.total_experts || "?"} experts · updated ${board.fantasypros?.last_updated || ""}</span>
      </div>
      <div id="board-table">${tableWrap((board.players || []).slice(0, 80).map(playerRow))}</div>
    </div>`;
  $("#pos-filter").onchange = async (e) => {
    const pos = e.target.value;
    const data = await api("/api/board?position=" + encodeURIComponent(pos));
    $("#board-table").innerHTML = tableWrap((data.players || []).slice(0, 80).map(playerRow));
    bindPlayerClicks();
  };
  bindPlayerClicks();
  startDraftPoll();
}

function startDraftPoll() {
  stopDraftPoll();
  state.poll = setInterval(async () => {
    if (location.hash.replace("#/", "") !== "draft") return stopDraftPoll();
    try {
      const draft = await api("/api/draft");
      if (JSON.stringify(draft.on_clock) !== JSON.stringify(state.draft?.on_clock) || draft.in_progress) {
        state.draft = draft;
        renderDraft();
      }
    } catch { /* keep last frame */ }
  }, 4000);
}

function stopDraftPoll() {
  if (state.poll) clearInterval(state.poll);
  state.poll = null;
}

async function renderStrategy() {
  const strategy = await api("/api/strategy");
  state.strategy = strategy;
  viewEl().innerHTML = `
    <div class="card">
      <h2>${strategy.name || "Plan"}</h2>
      <p>${strategy.philosophy || ""}</p>
      <label>Philosophy</label>
      <textarea id="phil">${strategy.philosophy || ""}</textarea>
      <h3>Round plan</h3>
      ${(strategy.round_plan || []).map((r, i) => `<div class="row"><span>R${r.round}</span><input data-i="${i}" class="rp-target" value="${r.target || ""}" style="flex:1" /></div>`).join("")}
      <p class="muted">QB floor round <input id="qb-floor" type="number" value="${strategy.qb_round_floor || 6}" style="width:70px"> · K/DST floor <input id="k-floor" type="number" value="${strategy.k_dst_round_floor || 13}" style="width:70px"></p>
      <button id="save-strat" type="button">Save plan</button>
    </div>`;
  $("#save-strat").onclick = async () => {
    const payload = {
      ...strategy,
      philosophy: $("#phil").value,
      qb_round_floor: Number($("#qb-floor").value),
      k_dst_round_floor: Number($("#k-floor").value),
      round_plan: (strategy.round_plan || []).map((r, i) => ({
        ...r,
        target: document.querySelector(`.rp-target[data-i="${i}"]`)?.value || r.target,
      })),
    };
    await api("/api/strategy", { method: "POST", body: JSON.stringify({ payload }) });
    alert("Plan saved locally. Watches and this plan are what we try to carry into ESPN.");
  };
}

async function renderRoster() {
  const roster = await api("/api/roster");
  state.roster = roster;
  viewEl().innerHTML = `
    <div class="card">
      <h2>${roster.team?.name || "Roster"}</h2>
      <p class="muted">${needLine(roster.need)}</p>
      ${roster.players.length ? tableWrap(roster.players.map(playerRow)) : "<p class='muted'>Empty — you are still pre-draft. Use Draft room and Predraft plan.</p>"}
    </div>`;
  bindPlayerClicks();
}

async function renderWaivers() {
  const data = await api("/api/waivers");
  viewEl().innerHTML = `
    <div class="card">
      <h2>Waiver / FA targets</h2>
      <p class="muted">${data.acquisition?.type} · ${data.note}</p>
      ${tableWrap((data.targets || []).map(playerRow))}
      <h3>Submit to ESPN</h3>
      <p class="muted">Preview first. Confirm sends the unofficial ESPN write. Claims can fail if ESPN changes the transaction payload.</p>
      <div class="filters">
        <input id="add-id" placeholder="Add player id" />
        <input id="drop-id" placeholder="Drop player id (optional)" />
        <select id="txn-type"><option>WAIVER</option><option>FREEAGENT</option></select>
        <button id="preview-txn" class="ghost" type="button">Preview</button>
        <button id="confirm-txn" type="button">Confirm on ESPN</button>
      </div>
      <pre id="txn-out" class="muted"></pre>
    </div>`;
  bindPlayerClicks();
  const send = async (confirm) => {
    const body = {
      type: $("#txn-type").value,
      add_player_id: Number($("#add-id").value) || null,
      drop_player_id: Number($("#drop-id").value) || null,
      confirm,
    };
    const out = await api("/api/espn/transaction", { method: "POST", body: JSON.stringify(body) });
    $("#txn-out").textContent = JSON.stringify(out, null, 2);
  };
  $("#preview-txn").onclick = () => send(false);
  $("#confirm-txn").onclick = () => send(true);
}

async function renderIntel() {
  const board = await api("/api/board?available=false");
  viewEl().innerHTML = `
    <div class="card">
      <div class="filters">
        <input id="q" placeholder="Search player" />
        <select id="pos-filter"><option>ALL</option><option>QB</option><option>RB</option><option>WR</option><option>TE</option><option>K</option><option>D/ST</option></select>
      </div>
      <div id="board-table">${tableWrap((board.players || []).slice(0, 100).map(playerRow))}</div>
    </div>`;
  const apply = () => {
    const q = ($("#q").value || "").toLowerCase();
    const pos = $("#pos-filter").value;
    const rows = (board.players || []).filter((p) => {
      const okPos = pos === "ALL" || p.position === pos;
      const okQ = !q || (p.name || "").toLowerCase().includes(q);
      return okPos && okQ;
    });
    $("#board-table").innerHTML = tableWrap(rows.slice(0, 100).map(playerRow));
    bindPlayerClicks();
  };
  $("#q").oninput = apply;
  $("#pos-filter").onchange = apply;
  bindPlayerClicks();
}

async function renderCompare() {
  viewEl().innerHTML = `
    <div class="card">
      <p class="muted">Open two or more players from Intel and they collect here, or paste ESPN ids.</p>
      <input id="cmp-ids" placeholder="4429795,4430807" style="width:320px" />
      <button id="cmp-go" type="button">Compare</button>
      <div id="cmp-out"></div>
    </div>`;
  $("#cmp-go").onclick = async () => {
    const ids = $("#cmp-ids").value;
    const data = await api("/api/compare?ids=" + encodeURIComponent(ids));
    $("#cmp-out").innerHTML = `<div class="grid cols-2">${(data.players || []).map(dossierHtml).join("")}</div>`;
  };
}

function kv(obj, skip = ["agent", "ok"]) {
  if (!obj || typeof obj !== "object") return "";
  return Object.entries(obj)
    .filter(([k, v]) => !skip.includes(k) && v !== null && v !== undefined && k !== "error")
    .map(([k, v]) => {
      if (Array.isArray(v)) {
        if (!v.length) return "";
        if (typeof v[0] === "object") {
          return `<div><span class="muted">${k}</span><ul>${v.slice(0, 4).map((item) => `<li>${item.headline || item.player || item.name || JSON.stringify(item).slice(0, 140)}</li>`).join("")}</ul></div>`;
        }
        return `<div class="row"><span>${k}</span><strong>${v.slice(0, 6).join(", ")}</strong></div>`;
      }
      if (typeof v === "object") return "";
      return `<div class="row"><span>${k.replaceAll("_", " ")}</span><strong>${v}</strong></div>`;
    })
    .join("");
}

function dossierHtml(d) {
  const p = d.player || {};
  const brief = d.brief || {};
  const agents = d.agents || {};
  return `<div class="card">
    <h2>${p.name || ""} ${posTag(p.position)}</h2>
    <p class="stat">${brief.verdict || ""}</p>
    <ul class="why">${(brief.headlines || []).map((h) => `<li>${h}</li>`).join("")}</ul>
    ${Object.values(agents).map((a) => `<div class="agent"><strong>${a.agent}</strong> ${a.ok ? "<span class='ok'>live</span>" : "<span class='err'>fail</span>"}
      ${kv(a)}</div>`).join("")}
    <button data-watch="${p.player_id}" type="button">Toggle watch</button>
  </div>`;
}

async function openPlayer(pid) {
  const drawer = $("#drawer");
  drawer.hidden = false;
  drawer.setAttribute("aria-hidden", "false");
  $("#drawer-body").innerHTML = "<p class='muted'>Loading player agents…</p>";
  const d = await api("/api/player/" + pid);
  $("#drawer-body").innerHTML = dossierHtml(d) + `
    <label>Private note</label>
    <textarea id="pnote">${d.note || ""}</textarea>
    <button id="save-note" type="button">Save note</button>
    <button class="ghost" id="espn-watch" type="button">Watch + try ESPN sync</button>`;
  $("#save-note").onclick = async () => {
    await api("/api/notes", { method: "POST", body: JSON.stringify({ player_id: pid, body: $("#pnote").value }) });
  };
  $("#drawer-body").querySelector("[data-watch]")?.addEventListener("click", async () => {
    await api("/api/watches", { method: "POST", body: JSON.stringify({ player_id: pid }) });
    openPlayer(pid);
  });
  $("#espn-watch").onclick = async () => {
    const out = await api("/api/watches", { method: "POST", body: JSON.stringify({ player_id: pid, confirm_espn: true }) });
    alert(out.espn?.espn_synced ? "Synced to ESPN watchlist" : "Saved locally. ESPN: " + (out.espn?.error || out.espn?.hint || "preview/disabled"));
  };
}

function bindPlayerClicks() {
  document.querySelectorAll("tr[data-pid], [data-open-pid]").forEach((row) => {
    row.onclick = () => openPlayer(row.dataset.pid || row.dataset.openPid);
  });
}

async function renderReports() {
  const r = await api("/api/reports");
  viewEl().innerHTML = `
    <div class="card">
      <h2>Draft kit</h2>
      <p>${r.league} · ${r.scoring.label} · generated ${when(r.generated_at)}</p>
      <h3>Targets</h3>
      ${tableWrap((r.targets || []).map(playerRow))}
      <h3>Playoff odds</h3>
      ${(r.playoff_odds || []).map((t) => `<div class="row"><span>${t.name}</span><strong>${t.odds}%</strong></div>`).join("")}
      <h3>Strategy</h3>
      <pre>${JSON.stringify(r.strategy, null, 2)}</pre>
    </div>`;
  bindPlayerClicks();
}

async function renderNews() {
  const n = await api("/api/news");
  viewEl().innerHTML = `
    <div class="grid cols-2">
      <div class="card"><h2>Headlines</h2>
        ${(n.headlines || []).map((a) => `<div class="row"><div><a href="${a.url || "#"}" target="_blank">${a.headline}</a><div class="muted">${a.published || ""}</div></div></div>`).join("")}
      </div>
      <div class="card"><h2>Injury report</h2>
        ${(n.injuries || []).slice(0, 60).map((i) => `<div class="row"><div><strong>${i.player}</strong> ${posTag(i.position)}<div class="muted">${i.team} · ${i.status}</div><div class="muted">${i.short || ""}</div></div></div>`).join("")}
      </div>
    </div>`;
}

async function renderSettings() {
  const health = await api("/api/health");
  const lg = state.league || (await api("/api/league"));
  viewEl().innerHTML = `
    <div class="card">
      <h2>ESPN connection</h2>
      <div class="row"><span>Mode</span><strong>${health.config.mode}</strong></div>
      <div class="row"><span>Authenticated</span><strong>${health.config.authenticated ? "yes" : "no"}</strong></div>
      <div class="row"><span>Cookies</span><strong>espn_s2 ${health.config.espn_s2} · SWID ${health.config.swid}</strong></div>
      <div class="row"><span>League</span><strong>${lg.league_id} / ${lg.year}</strong></div>
      <div class="row"><span>Local agent path</span><strong>${health.local_agent || "not mounted in this Cloud Agent"}</strong></div>
      <p class="muted">WSL copy lives at /home/omegasupreme/gridiron-intel. Push that repo to GitHub and add it to the Cloud environment to merge the original agent with this UI.</p>
      <h3>Chrome draft assistant</h3>
      <ol class="muted">
        <li>Open chrome://extensions and enable Developer mode.</li>
        <li>Load unpacked → <code>extension/</code> in this repo.</li>
        <li>Set the backend URL to this app (default http://127.0.0.1:8787).</li>
        <li>Open the ESPN draft or mock-draft room. The overlay reads ESPN live and asks Gridiron for VBD recs.</li>
      </ol>
      <p>Mock drafts in the coming days should use the ESPN mock room plus this overlay — same path as a FantasyPros draft plugin.</p>
    </div>`;
}

const routes = {
  home: renderHome,
  draft: renderDraft,
  strategy: renderStrategy,
  roster: renderRoster,
  waivers: renderWaivers,
  intel: renderIntel,
  compare: renderCompare,
  reports: renderReports,
  news: renderNews,
  settings: renderSettings,
};

async function route() {
  const name = (location.hash.replace("#/", "") || "home").split("?")[0];
  navTo(name);
  titles(name);
  viewEl().innerHTML = "<p class='muted'>Loading live ESPN…</p>";
  try {
    await (routes[name] || renderHome)();
  } catch (err) {
    viewEl().innerHTML = `<p class="err">${err.message}</p>`;
  }
}

$("#refresh-btn").onclick = async () => {
  await api("/api/refresh", { method: "POST" });
  route();
};
$("#drawer-close").onclick = () => {
  $("#drawer").hidden = true;
  $("#drawer").setAttribute("aria-hidden", "true");
};
window.addEventListener("hashchange", route);
if (!location.hash) location.hash = "#/home";
route();
