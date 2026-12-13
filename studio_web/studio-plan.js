(() => {
  const panel = byId("service-team-plan");
  const draft = byId("team-plan-draft");
  const members = byId("team-plan-members");
  const submit = byId("team-plan-submit");
  const add = byId("team-plan-add");
  const remove = byId("team-plan-remove");
  const saved = byId("team-plan-reopen");
  const savedPanel = byId("team-plan-saved");
  const previewPanel = byId("team-plan-preview");
  const download = byId("team-plan-download");
  const storageKey = "robot-system-open-team-plan";
  const states = { queue: "teamPlanQueue", work: "teamPlanWork", review: "teamPlanReview",
    blocked: "teamPlanBlocked", terminal: "teamPlanTerminal" };
  let preview = null;
  let currentDraft = null;
  let submittedSignature = null;
  let opened = null;
  let draftStatus = "";
  let savedStatus = "";
  let sending = false;
  let reading = false;

  function element(name, content, className) {
    const node = document.createElement(name);
    if (content) node.textContent = content;
    if (className) node.className = className;
    return node;
  }

  function draftValue() {
    return {
      title: draft.elements.title.value,
      outcome: draft.elements.outcome.value,
      tasks: [...members.children].map(row => ({
        title: row.querySelector('[name="task-title"]').value,
        outcome: row.querySelector('[name="task-outcome"]').value,
        paths: row.querySelector('[name="task-paths"]').value.split("\n").map(path => path.trim()).filter(Boolean),
      })),
    };
  }

  function updateRows() {
    [...members.children].forEach((row, index) => {
      row.querySelector("legend").textContent = t("teamPlanTask", { number: index + 1 });
    });
    add.disabled = members.children.length >= 8;
    remove.hidden = members.children.length <= 2;
  }

  function addMember() {
    const content = byId("team-plan-member").content.cloneNode(true);
    for (const node of content.querySelectorAll("[data-copy]")) node.textContent = t(node.dataset.copy);
    for (const node of content.querySelectorAll("[data-copy-placeholder]")) node.placeholder = t(node.dataset.copyPlaceholder);
    members.append(content);
    updateRows();
  }

  function dependencyView(plan, key) {
    if (!plan.dependencies.length) return element("p", t("teamPlanFree"));
    const titles = new Map(plan[key].map(item => [key === "tasks" ? item.id : item.ref, item.title]));
    const approved = new Set(plan.approvals?.filter(gate => gate.role === "terminal").map(gate => gate.id));
    const list = element("ul");
    for (const edge of plan.dependencies) {
      const message = approved.has(edge.approval_id) ? "teamPlanDependencyReleased" : "teamPlanDependency";
      list.append(element("li", t(message, { before: titles.get(edge.from), after: titles.get(edge.to) })));
    }
    return list;
  }

  function renderDraft() {
    const value = JSON.stringify(draftValue());
    const valid = preview?.signature === value;
    previewPanel.hidden = !valid;
    if (valid) previewPanel.replaceChildren(dependencyView(preview.response, "items"));
    submit.disabled = sending || !valid || submittedSignature === value;
    download.disabled = !valid;
    text("team-plan-draft-status", draftStatus ? t(draftStatus) : "");
  }

  function request(action, payload) {
    return api("/api/service-node/team-plan", { action, ...payload });
  }

  function openRecord(record) {
    opened = record;
    saved.elements.id.value = record.id;
    try { sessionStorage.setItem(storageKey, record.id); } catch { /* Optional tab state. */ }
    renderSaved();
  }

  function approvalForm(plan, item, gate) {
    if (gate.role === "terminal") {
      const evidence = element("details");
      evidence.append(element("summary", t("teamPlanAccepted")), element("p", gate.evidence));
      return evidence;
    }
    if (item.role !== "work" && item.role !== "terminal") return null;
    const details = element("details");
    const summary = element("summary", t("teamPlanAccept"));
    const form = element("form", "", "team-plan-approval-form");
    const label = element("label", t("teamPlanEvidence"));
    const notes = element("textarea");
    notes.required = true;
    notes.maxLength = 1200;
    notes.rows = 2;
    label.append(notes);
    const button = element("button", t("teamPlanAccept"));
    button.type = "submit";
    form.append(label, button);
    details.append(summary, form);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (reading) return;
      reading = true;
      button.disabled = true;
      text("team-plan-saved-status", t("teamPlanWorking"));
      try {
        const record = await request("approve", { id: plan.id, task_id: item.id, approval_id: gate.id, evidence: notes.value });
        savedStatus = "teamPlanApproved";
        openRecord(record);
        byId("team-plan-saved-status").focus({ preventScroll: true });
      } catch {
        savedStatus = "teamPlanRejected";
      } finally {
        reading = false;
        button.disabled = false;
        text("team-plan-saved-status", t(savedStatus));
      }
    });
    return details;
  }

  function renderSaved() {
    savedPanel.hidden = !opened;
    text("team-plan-saved-status", savedStatus ? t(savedStatus) : "");
    if (!opened) return;
    const title = element("h4", opened.title);
    const id = element("code", opened.id);
    const digest = element("details");
    digest.append(element("summary", t("teamPlanSha")), element("code", opened.plan_sha256));
    const list = element("ul", "", "team-plan-items");
    const approved = new Set(opened.approvals.filter(gate => gate.role === "terminal").map(gate => gate.id));
    const waiting = new Set(opened.dependencies.filter(edge => !approved.has(edge.approval_id)).map(edge => edge.to));
    for (const item of opened.tasks) {
      const row = element("li", "", "team-plan-record");
      const status = item.role === "queue" && waiting.has(item.id) ? "teamPlanWaitingApproval" : states[item.role];
      row.append(element("strong", item.title), element("p", t(status ?? item.role)), element("code", item.id));
      if (item.paths.length) {
        const files = element("details");
        files.append(element("summary", t("teamPlanPaths")));
        const paths = element("ul");
        for (const path of item.paths) {
          const entry = element("li");
          entry.append(element("code", path));
          paths.append(entry);
        }
        files.append(paths);
        row.append(files);
      } else {
        row.append(element("p", t("teamPlanReadOnly")));
      }
      const gate = opened.approvals.find(gate => gate.after_task_id === item.id);
      const controls = gate ? approvalForm(opened, item, gate) : null;
      if (controls) row.append(controls);
      list.append(row);
    }
    savedPanel.replaceChildren(title, id, digest, dependencyView(opened, "tasks"), list);
  }

  async function openSaved() {
    if (reading || !saved.elements.id.value) return;
    reading = true;
    savedStatus = "teamPlanWorking";
    renderSaved();
    try {
      const record = await request("read", { id: saved.elements.id.value.trim() });
      savedStatus = "teamPlanLoaded";
      openRecord(record);
    } catch {
      savedStatus = "teamPlanRejected";
    } finally {
      reading = false;
      renderSaved();
    }
  }

  draft.addEventListener("input", () => {
    draftStatus = "";
    renderDraft();
  });
  draft.addEventListener("submit", async event => {
    event.preventDefault();
    if (sending) return;
    const value = draftValue();
    const signature = JSON.stringify(value);
    if (currentDraft?.signature !== signature) currentDraft = { signature, payload: { ...value, request_id: crypto.randomUUID() } };
    const attempt = currentDraft;
    draftStatus = "teamPlanWorking";
    sending = true;
    renderDraft();
    try {
      const response = await request("preview", { plan: attempt.payload });
      if (JSON.stringify(draftValue()) === signature) {
        preview = { signature, payload: attempt.payload, response };
        draftStatus = "teamPlanReady";
      }
    } catch {
      draftStatus = "teamPlanRejected";
    } finally {
      sending = false;
      renderDraft();
    }
  });
  submit.addEventListener("click", async () => {
    if (submit.disabled || preview?.signature !== JSON.stringify(draftValue())) return;
    sending = true;
    draftStatus = "teamPlanWorking";
    renderDraft();
    try {
      const record = await request("submit", { plan: preview.payload, sha256: preview.response.sha256 });
      draftStatus = "teamPlanSent";
      savedStatus = "teamPlanLoaded";
      openRecord(record);
      submittedSignature = preview.signature;
    } catch {
      draftStatus = "teamPlanRejected";
    } finally {
      sending = false;
      renderDraft();
    }
  });
  download.addEventListener("click", () => {
    if (!preview || preview.signature !== JSON.stringify(draftValue())) return;
    const file = new Blob([JSON.stringify(preview.payload, null, 2) + "\n"], { type: "application/json" });
    const link = document.createElement("a");
    link.download = "robot-system-team-plan.json";
    link.href = URL.createObjectURL(file);
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  add.addEventListener("click", () => { addMember(); draftStatus = ""; renderDraft(); });
  remove.addEventListener("click", () => {
    if (members.children.length <= 2) return;
    members.lastElementChild.remove();
    updateRows();
    draftStatus = "";
    renderDraft();
  });
  saved.addEventListener("submit", event => { event.preventDefault(); openSaved(); });
  panel.addEventListener("toggle", () => {
    if (!panel.open || opened || saved.elements.id.value) return;
    try { saved.elements.id.value = sessionStorage.getItem(storageKey) || ""; } catch { /* Optional tab state. */ }
    openSaved();
  });
  document.addEventListener("studio-language", () => { updateRows(); renderDraft(); renderSaved(); });
  addMember();
  addMember();
})();
