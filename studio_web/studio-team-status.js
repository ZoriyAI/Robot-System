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
  let receipts = null;
  let receiptQuery = "";
  let selectedReceipt = null;
  let metrics = null;
  let reading = "";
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
    if (roleLabels[item.role]) detail.append(element("p", t("teamStatusCurrentPhase", {phase: t(roleLabels[item.role])})));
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
    const controls = element("div");
    controls.className = "team-attempts";
    const read = element("button", t(receipts ? "teamAttemptsRefresh" : "teamAttemptsOpen"));
    read.type = "button";
    read.className = "secondary";
    read.disabled = busy;
    read.addEventListener("click", () => loadReceipts(item.id));
    controls.append(read);
    if (receipts) controls.append(showReceipts());
    detail.append(controls);
  }

  function findReceipt() {
    const finder = element("details");
    finder.append(element("summary", t("teamAttemptFind")));
    const lookup = element("form");
    const label = element("label");
    const field = element("input");
    field.value = receiptQuery;
    field.pattern = "agent-attempt-[a-f0-9]{32}";
    field.maxLength = 46;
    field.required = true;
    field.spellcheck = false;
    field.autocomplete = "off";
    label.append(element("span", t("teamAttemptReference")), field);
    const submit = element("button", t("teamAttemptFind"));
    submit.type = "submit";
    submit.className = "secondary";
    lookup.append(label, submit);
    lookup.addEventListener("submit", event => {
      event.preventDefault();
      receiptQuery = field.value.trim();
      loadReceipts(task.item.id, receiptQuery);
    });
    finder.append(lookup);
    return finder;
  }

  function showReceipts() {
    const result = element("div");
    result.id = "team-attempt-readout";
    result.tabIndex = -1;
    result.append(element("h4", t("teamAttemptsHeading")));
    if (receipts.error) result.append(element("p", receipts.error));
    else if (!receipts.enabled) result.append(element("p", t("teamAttemptsUnavailable")));
    else if (!receipts.attempts.length) result.append(element("p", t("teamAttemptsEmpty")));
    if (receipts.attempts?.length) {
      const list = element("ul");
      for (const attempt of receipts.attempts) {
        const row = element("li");
        const worker = t(attempt.worker === "worker-one" ? "serviceNodeWorkerOne" : "serviceNodeWorkerTwo");
        row.append(element("strong", worker + " · " + attempt.model));
        const outcomes = {awaiting_review: "teamAttemptReview", runner_failed: "teamAttemptFailed",
          runner_timeout: "teamAttemptTimeout", invalid_result: "teamAttemptInvalid"};
        const seconds = new Intl.NumberFormat(studioLanguage, { maximumFractionDigits: 3 }).format(attempt.elapsed_ms / 1000);
        row.append(element("p", t(outcomes[attempt.outcome]) + " · " + t("serviceWorkerTime", {duration: seconds})));
        const notes = element("details");
        notes.append(element("summary", t("teamAttemptDetails")), element("p", localTime(attempt.stored_at)),
          element("p", t("teamAttemptReference")), element("code", attempt.receipt_id),
          element("p", t("teamAttemptDigest")), element("code", attempt.receipt_sha256));
        row.append(notes);
        list.append(row);
      }
      result.append(list);
    }
    if (receipts.truncated) result.append(element("p", t("teamAttemptsLimited")));
    if (receipts.enabled) {
      result.append(findReceipt());
      if (receipts.attempts?.length) {
        const measure = element("button", t(metrics ? "teamMetricsRefresh" : "teamMetricsOpen"));
        measure.type = "button";
        measure.className = "secondary team-metrics-action";
        measure.disabled = busy;
        measure.addEventListener("click", loadMetrics);
        result.append(measure);
        if (metrics) result.append(showMetrics());
      }
    }
    return result;
  }

  function showMetrics() {
    const result = element("section");
    result.id = "team-attempt-metrics";
    result.tabIndex = -1;
    result.append(element("h4", t("teamMetricsHeading")));
    if (metrics.error) {
      result.append(element("p", metrics.error));
      return result;
    }
    const {usage, outcomes} = metrics;
    const format = new Intl.NumberFormat(studioLanguage, {maximumFractionDigits: 3});
    const text = value => value === null ? t("teamMetricsUnknown") : format.format(value);
    const facts = [
      ["teamMetricsAttempts", text(metrics.attempts)],
      ["teamMetricsReady", text(outcomes.awaiting_review)],
      ["teamMetricsAdapter", metrics.adapter_ms_sum === null ? t("teamMetricsUnknown")
        : t("teamMetricsSeconds", {value: text(metrics.adapter_ms_sum / 1000)})],
      ["teamMetricsInput", text(usage.known_totals.input_tokens)],
      ["teamMetricsOutput", text(usage.known_totals.output_tokens)],
    ];
    const values = element("dl");
    for (const [label, value] of facts) {
      const cell = element("div");
      cell.append(element("dt", t(label)), element("dd", value));
      values.append(cell);
    }
    result.append(values, element("p", t("teamMetricsCoverage", {
      measured: usage.fully_metered_attempts, total: metrics.attempts,
    })));
    if (!usage.coverage_complete) result.append(element("p", t("teamMetricsPartial")));
    return result;
  }

  async function loadMetrics() {
    if (busy || !task) return;
    const task_id = task.item.id;
    const query = selectedReceipt ? {task_id, receipt_id: selectedReceipt} : {task_id};
    busy = true;
    reading = "teamMetricsLoading";
    errorText = "";
    render();
    try {
      metrics = await api("/api/service-node/team-attempt-metrics", query);
      if (metrics.task_id !== task_id) throw new Error(t("teamAttemptUsage"));
    } catch (error) {
      metrics = {error: error.message};
    } finally {
      busy = false;
      reading = "";
      render({item: true});
      byId("team-attempt-metrics")?.focus();
    }
  }

  async function loadReceipts(task_id, receipt_id = null) {
    if (busy) return;
    busy = true;
    reading = "teamAttemptsReading";
    metrics = null;
    selectedReceipt = receipt_id;
    errorText = "";
    render();
    try {
      const query = receipt_id ? {task_id, receipt_id} : {task_id};
      receipts = await api("/api/service-node/team-attempts", query);
      if (receipts.task_id !== task_id) throw new Error(t("teamAttemptRead"));
    } catch (error) {
      receipts = {error: error.message};
    } finally {
      busy = false;
      reading = "";
      render({item: true});
      byId("team-attempt-readout")?.focus();
    }
  }

  function render({ cards = false, item = false } = {}) {
    refresh.disabled = busy;
    for (const input of form.elements) input.disabled = busy;
    for (const button of panel.querySelectorAll("article button, #team-status-detail button")) button.disabled = busy;
    if (cards) showOverview();
    if (item) showTask();
    message.textContent = errorText || (busy ? t(reading || "scheduleBusy") : "");
    message.classList.toggle("error", Boolean(errorText));
  }

  async function load(taskId = null, announce = false) {
    if (busy) return;
    const inspecting = taskId !== null;
    if (inspecting) {
      receipts = null;
      receiptQuery = "";
      metrics = null;
      selectedReceipt = null;
    }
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
