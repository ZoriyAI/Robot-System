"use strict";

{
  const versionSelect = byId("skill-version");
  const editor = byId("skill-editor");
  const draft = byId("skill-draft");
  const taskList = byId("skill-tasks");
  const skillKey = ({ name, version }) => `${name}.r${version}`;
  let versions = [];
  let catalogueLoaded = false;
  let tasks = [];
  let renderedTasks;
  let guestId;
  let loading = false;
  let busy = false;
  let checkedDraft;
  let pendingRun;
  let feedback;
  let revision = 0;

  const selectedSkill = () => versions.find((skill) => skillKey(skill) === versionSelect.value);
  const readyJob = () => active?.simulation_ready ? active.id : undefined;

  function showFeedback(key, fields = {}, error = false) {
    feedback = { key, fields, error };
    text("skill-feedback", t(key, fields));
    byId("skill-feedback").classList.toggle("error", error);
  }

  function renderSelection() {
    const skill = selectedSkill();
    text("skill-summary", skill?.description || "");
    const command = byId("skill-command");
    byId("skill-parameters").hidden = !skill;
    command.textContent = skill ? JSON.stringify(
      { device_id: skill.device_id, operation: skill.operation, arguments: skill.arguments }, null, 2,
    ) : "";
    versionSelect.disabled = versions.length === 0;
    byId("skill-copy").disabled = !skill;
    updateSkillButtons();
  }

  function renderVersions(preferred = versionSelect.value) {
    versions.sort((left, right) => left.name.localeCompare(right.name) || right.version - left.version);
    const items = versions.map((skill) => new Option(`${skill.name} · r${skill.version}`, skillKey(skill)));
    const placeholder = catalogueLoaded ? "noSkills" : "loadingSkills";
    versionSelect.replaceChildren(...(items.length ? items : [new Option(t(placeholder), "")]));
    if (versions.some((skill) => skillKey(skill) === preferred)) versionSelect.value = preferred;
    renderSelection();
  }

  function updateSkillButtons() {
    byId("skill-run").disabled = !readyJob() || !selectedSkill() || busy;
    byId("skill-publish").disabled = checkedDraft !== draft.value || busy;
    editor.querySelector("button[type=submit]").disabled = busy;
    for (const retry of taskList.querySelectorAll("[data-retry]")) retry.disabled = !readyJob() || busy;
  }

  function renderTasks() {
    const signature = JSON.stringify([studioLanguage, tasks]);
    byId("skill-empty").hidden = tasks.length > 0;
    if (signature === renderedTasks) return;
    renderedTasks = signature;
    const opened = new Set([...taskList.querySelectorAll("details[open]")].map((detail) => detail.dataset.task));
    taskList.replaceChildren();
    for (const task of tasks) {
      const row = document.createElement("li");
      const title = document.createElement("strong");
      title.textContent = `${task.command.operation ?? t("taskId", { id: task.id })} · ${t(task.status)}`;
      row.append(title);
      const identity = document.createElement("p");
      identity.textContent = t("taskId", { id: task.id });
      row.append(identity);
      for (const [key, id] of [["retryOf", task.retry_of], ["retryAttempt", task.retry?.attempt_id]]) {
        if (!id) continue;
        const link = document.createElement("p");
        link.textContent = t(key, { id });
        row.append(link);
      }
      if (task.response?.error) {
        const problem = document.createElement("p");
        problem.textContent = serverMessage(task.response.error);
        row.append(problem);
      }
      const detail = document.createElement("details");
      detail.dataset.task = task.id;
      detail.open = opened.has(task.id);
      const caption = document.createElement("summary");
      caption.textContent = t("taskDetails");
      const result = document.createElement("pre");
      result.textContent = JSON.stringify({ command: task.command, response: task.response }, null, 2);
      detail.append(caption, result);
      if (["outside_workspace", "emergency_stop_active", "device_unavailable", "stale_generation",
           "expired_snapshot", "invalid_arguments"].includes(task.response?.error)) {
        const hint = document.createElement("p");
        hint.textContent = t("rejectionReplay");
        const command = document.createElement("pre");
        command.textContent = "python3 -B vm_smoke.py --rejections-output robot-rejections.json";
        detail.append(hint, command);
      }
      row.append(detail);
      if (task.retry?.available) {
        const retry = document.createElement("button");
        retry.type = "button";
        retry.className = "secondary";
        retry.dataset.retry = task.id;
        retry.textContent = t("retry");
        retry.addEventListener("click", () => retryTask(task.id));
        row.append(retry);
      }
      taskList.append(row);
    }
    updateSkillButtons();
  }

  async function refreshSkills() {
    const result = await api("/api/skills");
    versions = result.skills;
    catalogueLoaded = true;
    renderVersions();
  }

  async function refreshTasks() {
    const job = readyJob();
    if (!job || loading || busy) return;
    const currentRevision = revision;
    loading = true;
    try {
      const data = await api("/api/tasks");
      if (readyJob() === job && revision === currentRevision) {
        tasks = data.tasks;
        renderTasks();
      }
    } finally {
      loading = false;
    }
  }

  async function execute(action) {
    if (busy) return;
    busy = true;
    revision++;
    updateSkillButtons();
    try {
      await action();
    } catch (error) {
      showFeedback(error.message, {}, true);
    } finally {
      busy = false;
      updateSkillButtons();
    }
  }

  const draftDocument = () => {
    try {
      return JSON.parse(draft.value);
    } catch {
      throw new Error("invalidJson");
    }
  };

  byId("start-simulator").addEventListener("click", () => start("simulation", {
    live: true, ...simulationOptions(byId("skills-accelerator").value),
  }));
  byId("stop-simulator").addEventListener("click", () => {
    submit("/api/jobs/cancel", { id: active.id }, "jobCancelRequested");
  });
  versionSelect.addEventListener("change", renderSelection);
  byId("skill-copy").addEventListener("click", () => {
    const skill = selectedSkill();
    const newest = Math.max(...versions.filter((item) => item.name === skill.name).map((item) => item.version));
    draft.value = JSON.stringify({ ...skill, version: newest + 1 }, null, 2);
    checkedDraft = undefined;
    updateSkillButtons();
    draft.focus();
  });
  draft.addEventListener("input", () => {
    checkedDraft = undefined;
    showFeedback("");
    updateSkillButtons();
  });
  editor.addEventListener("submit", (event) => {
    event.preventDefault();
    execute(async () => {
      const source = draft.value;
      await api("/api/skills/check", { skill: draftDocument() });
      if (source === draft.value) {
        checkedDraft = source;
        showFeedback("draftValid");
      }
    });
  });
  byId("skill-publish").addEventListener("click", () => execute(async () => {
    const { skill } = await api("/api/skills/publish", { skill: draftDocument() });
    checkedDraft = undefined;
    versions.push(skill);
    renderVersions(skillKey(skill));
    showFeedback("skillPublished", skill);
  }));
  byId("skill-run").addEventListener("click", () => execute(async () => {
    const skill = selectedSkill();
    const job = readyJob();
    if (!job || !skill) return;
    const key = `${job}/${skillKey(skill)}`;
    if (pendingRun?.key !== key) pendingRun = { key, id: crypto.randomUUID() };
    const result = await api("/api/skills/run", {
      job_id: job, name: skill.name, version: skill.version, request_id: pendingRun.id,
    });
    pendingRun = undefined;
    showFeedback("taskAccepted", result);
  }));

  function retryTask(taskId) {
    execute(async () => {
      const job = readyJob();
      if (!job) return;
      const attempt = await api("/api/tasks/retry", { job_id: job, task_id: taskId });
      const source = tasks.find(({ id }) => id === taskId);
      if (source) source.retry = { available: false, attempt_id: attempt.id };
      renderTasks();
      showFeedback("retryAccepted", attempt);
    });
  }

  function renderGuest() {
    const job = readyJob();
    if (job && job !== guestId) {
      guestId = job;
      tasks = [];
      renderTasks();
    }
    const simulatorActive = active?.interactive_simulation && ["running", "cancelling"].includes(active.status);
    byId("start-simulator").hidden = Boolean(simulatorActive);
    byId("stop-simulator").hidden = !simulatorActive;
    byId("stop-simulator").disabled = submitting || active?.status === "cancelling";
    byId("prereq-skills").hidden = Boolean(simulatorActive);
    byId("skills-accelerator-field").hidden = Boolean(simulatorActive);
    const status = job ? "simReady" : active?.status === "cancelling" && simulatorActive ? "simStopping" :
      simulatorActive ? "simStarting" : "simNotRunning";
    const nextMessage = !job && simulatorActive && active.status === "running"
      ? simulationStartupText(active) || t(status) : t(status);
    if (byId("skills-guest-status").textContent !== nextMessage) text("skills-guest-status", nextMessage);
    updateSkillButtons();
  }

  function refreshVisibleSkills() {
    renderGuest();
    if (location.hash !== "#skills" || !token) return;
    if (!catalogueLoaded && !loading) {
      loading = true;
      refreshSkills().catch((error) => showFeedback(error.message, {}, true)).finally(() => { loading = false; });
    } else {
      refreshTasks().catch((error) => showFeedback(error.message, {}, true));
    }
  }

  document.addEventListener("studio-job", refreshVisibleSkills);
  window.addEventListener("hashchange", refreshVisibleSkills);
  document.addEventListener("studio-language", () => {
    renderVersions();
    renderTasks();
    renderGuest();
    if (feedback) showFeedback(feedback.key, feedback.fields, feedback.error);
  });
  renderVersions();
  renderTasks();
}
