(() => {
  const panel = document.createElement("div");
  panel.id = "gi-overlay";
  panel.innerHTML = `<header>GRIDIRON INTEL</header><div class="body">Connecting to ESPN draft…</div>`;
  document.documentElement.appendChild(panel);

  const params = new URLSearchParams(location.search);
  const leagueId = params.get("leagueId") || params.get("leagueid");
  const season = params.get("seasonId") || params.get("season") || String(new Date().getFullYear());

  async function backendUrl() {
    try {
      const stored = await chrome.storage.sync.get("backendUrl");
      return stored.backendUrl || "http://127.0.0.1:8787";
    } catch {
      return "http://127.0.0.1:8787";
    }
  }

  async function espnDraft() {
    if (!leagueId) return null;
    const url = `https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/${season}/segments/0/leagues/${leagueId}?view=mDraftDetail&view=mSettings`;
    const res = await fetch(url, { credentials: "include" });
    if (!res.ok) throw new Error("ESPN draft HTTP " + res.status);
    return res.json();
  }

  function draftedIds(payload) {
    const picks = (payload.draftDetail && payload.draftDetail.picks) || [];
        return picks.map((p) => p.playerId).filter((id) => id && id > 0);
  }

  function render(recs, meta) {
    const best = (recs.best || [])[0];
    const alts = (recs.best || []).slice(0, 6);
    panel.querySelector(".body").innerHTML = `
      <div class="muted">${meta}</div>
      <div class="best">${best ? best.name : "Waiting for board"}</div>
      <div class="muted">${best ? (best.position || "") + " · ECR " + (best.ecr || "—") + " · VBD " + (best.vbd || "—") : ""}</div>
      ${alts
        .map(
          (p, i) =>
            `<div class="pick"><strong>${i + 1}. ${p.name}</strong> <span class="muted">${p.position} · score ${p.pick_score}</span></div>`
        )
        .join("")}
      <p class="muted">You still pick in ESPN. This overlay is read-only like FantasyPros — it does not auto-draft.</p>
    `;
  }

  async function tick() {
    try {
      const base = await backendUrl();
      let meta = "Gridiron backend " + base;
      let recs;
      if (leagueId) {
        const espn = await espnDraft();
        const ids = draftedIds(espn);
        const inProgress = espn.draftDetail && espn.draftDetail.inProgress;
        meta = `ESPN ${inProgress ? "LIVE" : "idle"} · ${ids.length} drafted · league ${leagueId}`;
        recs = await fetch(base + "/api/draft/sync", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ drafted_ids: ids }),
        }).then((r) => r.json());
      } else {
        recs = await fetch(base + "/api/recommendations").then((r) => r.json());
      }
      render(recs, meta);
    } catch (err) {
      panel.querySelector(".body").innerHTML = `<p>Could not reach Gridiron Intel or ESPN.<br>${err.message}<br>Start the app: <code>python -m gridiron_intel</code></p>`;
    }
  }

  tick();
  setInterval(tick, 2500);
})();
