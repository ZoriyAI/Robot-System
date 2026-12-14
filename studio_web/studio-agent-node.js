"use strict";

(() => {
  const panel = byId("agent-node-panel");
  const form = byId("agent-node-form");
  const fields = form.elements;
  const save = byId("agent-node-save");
  const control = byId("agent-node-control");
  const contents = byId("agent-node-status");
  const keys = ["main_key", "worker_token", "viewer_token"];
  const connections = ["binary", "main_url", "team_url", ...keys];
  let busy = false;
  let profileLoaded = false;
  let checked = null;
  let schedule = null;
  let activity = [];
  let capacity = null;
  let shareAttempts = false;
  let message = "";
  let failure = "";

  function setModels(models, selected = "") {
    fields.model.replaceChildren(...models.map(model => new Option(model, model, false, model === selected)));
    byId("agent-node-model").hidden = !models.length;
  }

  function render() {
    const status = busy || !profileLoaded ? "scheduleBusy" : message || (schedule?.pending ? "schedulePending"
      : schedule?.active ? "scheduleActive" : schedule?.settings ? "scheduleInactive" : "scheduleUnconfigured");
    const memory = checked && !checked.memory && message === "agentNodeChecked" ? " " + t("agentNodeMemoryOff") : "";
    const sharing = (checked?.share_attempts || shareAttempts) ? " " + t("agentReceiptShareActive") : "";
    contents.textContent = failure || t(status, { version: checked?.version, model: fields.model.value }) + memory + sharing;
    contents.classList.toggle("error", Boolean(failure));
    const admission = byId("agent-node-capacity");
    const labels = {ready: "agentCapacityReady", busy: "agentCapacityBusy", unavailable: "agentCapacityUnavailable",
      legacy: "agentCapacityLegacy", access_denied: "agentCapacityAccess", unknown: "agentCapacityUnknown"};
    const label = labels[capacity?.state];
    admission.hidden = !label;
    if (label) {
      const time = new Intl.DateTimeFormat(studioLanguage, {dateStyle: "short", timeStyle: "medium"})
        .format(new Date(capacity.observed_at));
      admission.textContent = t(label, {model: capacity.model}) + " " + t("teamStatusObserved", {time}) + ".";
    }
    for (const input of fields) input.disabled = busy || !profileLoaded;
    save.disabled = busy || !profileLoaded || !checked?.models.includes(fields.model.value);
    control.hidden = !schedule?.settings;
    control.textContent = t(schedule?.active && !schedule?.pending ? "schedulePause" : "scheduleResume");
    byId("agent-node-attempt-empty").hidden = !schedule?.settings || Boolean(activity.length);
    byId("agent-node-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
      (studioLanguage === "ru" ? "AGENT-NODE.md" : "AGENT-NODE.en.md");
    renderWorkerReceipts(byId("agent-node-attempts"), activity);
  }

  function requestData(action) {
    const data = { action, role: fields.role.value };
    if (action === "probe" || action === "configure") {
      for (const name of [...connections, "model"]) data[name] = fields[name].value.trim();
      data.context = fields.context.valueAsNumber;
      data.interval = fields.interval.valueAsNumber;
      data.dispatch = fields.dispatch.value;
    }
    return data;
  }

  async function update(action, { fill = false, announce = false } = {}) {
    if (busy) return;
    if (action === "probe" || action === "configure") {
      if (!fields.context.validity.valid) fields.context.closest("details").open = true;
      if (!form.reportValidity()) return;
    }
    const data = requestData(action);
    busy = true;
    failure = "";
    message = "";
    if (action === "probe") checked = null;
    render();
    try {
      const result = await api("/api/agent-node", data);
      if (result.schedule) schedule = result.schedule;
      if (Array.isArray(result.attempts)) activity = result.attempts;
      if (action === "status" || action === "configure") shareAttempts = result.profile?.share_attempts === true;
      if (action === "status") capacity = result.capacity || null;
      if (action === "status" && fill) {
        const profile = result.profile;
        for (const name of connections) fields[name].value = profile?.[name] ?? "";
        fields.context.value = profile?.context ?? 8192;
        fields.interval.value = schedule?.settings?.interval ?? 300;
        fields.dispatch.value = profile?.dispatch ?? "prepared";
        checked = null;
        setModels(profile?.model ? [profile.model] : []);
      }
      if (action === "probe") {
        checked = result;
        setModels(result.models, data.model);
        message = result.models.length ? "agentNodeChecked" : "agentNodeNoModels";
      }
      if (action === "configure") {
        capacity = null;
        checked = result;
        for (const key of keys) fields[key].value = "";
        message = "agentNodeSaved";
      }
    } catch (error) {
      failure = error.message;
    } finally {
      if (action === "status") profileLoaded = true;
      busy = false;
      render();
      if (announce) contents.focus();
    }
  }

  panel.addEventListener("toggle", () => { if (panel.open && !profileLoaded) update("status", { fill: true }); });
  byId("agent-node-named-role").addEventListener("submit", event => {
    event.preventDefault();
    if (busy) return;
    const role = event.currentTarget.elements.worker_id.value.trim();
    knownAgentRoles.add(role);
    extendWorkerSelect(fields.role, knownAgentRoles);
    fields.role.value = role;
    fields.role.dispatchEvent(new Event("change"));
    event.currentTarget.closest("details").open = false;
    fields.role.focus();
  });
  fields.role.addEventListener("change", () => {
    profileLoaded = false;
    schedule = null;
    activity = [];
    capacity = null;
    shareAttempts = false;
    checked = null;
    for (const name of connections) fields[name].value = "";
    setModels([]);
    update("status", { fill: true });
  });
  for (const name of connections) fields[name].addEventListener("input", () => {
    checked = null;
    setModels([]);
    message = "";
    failure = "";
    render();
  });
  byId("agent-node-probe").addEventListener("click", () => update("probe", { announce: true }));
  byId("agent-node-refresh").addEventListener("click", () => update("status", { announce: true }));
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!save.disabled) update("configure", { announce: true });
  });
  control.addEventListener("click", () => update(schedule?.active && !schedule.pending ? "pause" : "resume", { announce: true }));
  document.addEventListener("studio-language", render);
  render();
})();
