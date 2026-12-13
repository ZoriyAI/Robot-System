"use strict";

(() => {
  const panel = byId("team-status-panel");
  const form = byId("team-status-task-form");
  const refresh = byId("team-status-refresh");
  const overview = byId("team-status-overview");
  const detail = byId("team-status-detail");
  const message = byId("team-status-message");
  const roleLabels = { queue: "teamStatusRoleQueue", work: "teamStatusRoleWork", review: "teamStatusRoleReview",
    blocked: "teamStatusRoleBlocked", terminal: "teamStatusRoleTerminal" };
  let snapshot = null;
  let task = null;
  let busy = false;
  let errorText = "";

  function element(name, content = "") {
    const node = document.createElement(name);
    node.textContent = content;
    return node;
  }

  function localTime(value) {
    return new Intl.DateTimeFormat(studioLanguage, { dateStyle: "short", timeStyle: "medium" }).format(new Date(value));
  }

  function observation(value) {
    const time = element("time", t("teamStatusObserved", { time: localTime(value) }));
    time.dateTime = value;
    time.className = "team-status-observed";
    return time;
  }

  function inspectButton(title, id) {
    const button = element("button", title);
    button.type = "button";
    button.className = "secondary";
    button.disabled = busy;
    button.addEventListener("click", () => {
      form.elements.task_id.value = id;
      load(id, true);
    });
    return button;
  }

  function showOverview() {
    overview.hidden = !snapshot;
    overview.replaceChildren();
    if (!snapshot) return;
    const groups = [["ready", "teamStatusReady"], ["active", "teamStatusActive"], ["blocked", "teamStatusBlocked"]];
    for (const [name, label] of groups) {
      const data = snapshot[name];
      const card = element("article");
      card.append(element("h4", t(label) + " · " + data.total));
      if (data.items.length) {
        const list = element("ul");
        for (const item of data.items) {
          const line = element("li");
          line.append(inspectButton(item.title, item.id));
          list.append(line);
        }
        card.append(list);
      }
      if (data.truncated) card.append(element("small", t("teamStatusRange", { count: data.items.length, total: data.total })));
      if (name === "ready" && snapshot.wait_reason) {
        card.append(element("small", t(snapshot.wait_reason === "claim_held" ? "teamStatusWaitingClaims" : "teamStatusWaitingDependency")));
      }
      if (name === "active") card.append(element("small", t("teamStatusClaimCounts", snapshot.claim_counts)));
      overview.append(card);
    }
    overview.append(observation(snapshot.observed_at));
  }

  function showTask() {
    detail.hidden = !task;
    detail.replaceChildren();
    if (!task) return;
    const { item, lease, gate } = task;
    detail.append(element("h4", item.title), element("code", item.id));
    if (roleLabels[item.role]) detail.append(element("p", t(roleLabels[item.role])));
    if (lease.state === "held") {
      const worker = lease.worker === "worker-one" ? t("serviceNodeWorkerOne") :
        lease.worker === "worker-two" ? t("serviceNodeWorkerTwo") : t("teamStatusWorkerUnknown");
      detail.append(element("p", t("teamStatusLeaseHeld", { worker, time: localTime(lease.expires_at) })));
    } else {
      detail.append(element("p", t(lease.state === "expired" ? "teamStatusLeaseExpired" : "teamStatusLeaseUnclaimed")));
    }
    const labels = { note: "teamStatusGateNote", dependency: "teamStatusGateDependency",
      lease: "teamStatusGateResource", table: "teamStatusGatePhase" };
    const next = gate.can_advance ? "teamStatusGateReady" : labels[gate.reason];
    if (next) detail.append(element("p", t(next, { count: gate.reason === "note" ? gate.missing_note_count : gate.dependency_count })));
    if (gate.dependency_ids.length) {
      const links = element("ul");
      for (const id of gate.dependency_ids) {
        const line = element("li");
        line.append(inspectButton(id, id));
        links.append(line);
      }
      detail.append(links);
    }
    detail.append(observation(task.observed_at));
  }

  function render({ cards = false, item = false } = {}) {
    refresh.disabled = busy;
    for (const input of form.elements) input.disabled = busy;
    for (const button of panel.querySelectorAll("article button, #team-status-detail button")) button.disabled = busy;
    if (cards) showOverview();
    if (item) showTask();
    message.textContent = errorText || (busy ? t("scheduleBusy") : "");
    message.classList.toggle("error", Boolean(errorText));
  }

  async function load(taskId = null, announce = false) {
    if (busy) return;
    const inspecting = taskId !== null;
    busy = true;
    errorText = "";
    render();
    try {
      const value = await api("/api/service-node/team-status", inspecting ? { task_id: taskId } : {});
      if (inspecting) task = value;
      else snapshot = value;
    } catch (error) {
      errorText = error.message;
      if (inspecting) task = null;
      else snapshot = null;
    } finally {
      busy = false;
      render({ cards: !inspecting, item: inspecting });
      if (announce && errorText) message.focus();
      else if (announce && inspecting) detail.focus();
    }
  }

  panel.addEventListener("toggle", () => { if (panel.open) load(); });
  refresh.addEventListener("click", () => load(null, true));
  form.addEventListener("submit", event => {
    event.preventDefault();
    load(form.elements.task_id.value.trim().toLowerCase(), true);
  });
  document.addEventListener("studio-language", () => render({ cards: true, item: true }));
})();
