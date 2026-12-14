"use strict";

const byId = (id) => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const number = (value, digits = 1) => new Intl.NumberFormat(studioLanguage, { maximumFractionDigits: digits }).format(value);
const gib = (bytes) => bytes === null ? t("unknown") : t("gib", { value: number(bytes / (1024 ** 3)) });
let token;
let active;
let submitting = false;
let statusRevision = 0;
let pendingConsoleWrite;
let lastSessions = "";
let lastModelServers = "";
let lastTrainingSessions = "";
let lastSnapshot = "";
let latestStatus;
let latestHost;
let latestBenchmarks;
const checks = {};
const pendingChecks = new Map();
const consoleFeedback = byId("guest-feedback");
const consoleFeedbackHome = document.createComment("Guest feedback");
consoleFeedback.before(consoleFeedbackHome);
const panels = ["setup", "workspace", "tools", "skills"];

applyStudioLanguage(initialStudioLanguage());

function notice(message, error = false) {
  const region = byId("notice");
  region.textContent = message;
  region.hidden = !message;
  region.classList.toggle("error", error);
}

async function api(path, value) {
  const response = await fetch(path, value === undefined ? {
    headers: token ? { "X-Studio-Token": token } : {},
  } : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Studio-Token": token },
    body: JSON.stringify(value),
  });
  const data = await response.json();
  const problem = data.preflight?.problems?.[0];
  if (!response.ok) throw new Error(problem ? preflightMessage(problem) : serverMessage(data.error || "requestError"), {cause:data.error});
  return data;
}

function section() {
  const target = panels.includes(location.hash.slice(1)) ? location.hash : "#setup";
  document.querySelectorAll(".page").forEach((page) => { page.hidden = `#${page.id}` !== target; });
  document.querySelectorAll("nav a").forEach((link) => {
    if (link.hash === target) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (token && location.hash) api("/api/panel", { panel: target.slice(1) }).catch(() => {});
}
window.addEventListener("hashchange", section);
section();

function listItem(container, label) {
  const element = document.createElement("li");
  const title = document.createElement("span");
  title.textContent = label;
  element.append(title);
  container.append(element);
  return element;
}

function updateButtons() {
  const activeJob = ["running", "cancelling"].includes(active?.status);
  document.querySelectorAll("[data-start]").forEach((button) => {
    button.disabled = !token || submitting || activeJob ||
      (button.dataset.preflight && !checks[button.dataset.preflight]?.ready) ||
      ((button.form?.id === "resume-form" || "selected" in button.dataset)
        && !byId("resume-form").elements.session.value);
  });
  document.querySelectorAll("[data-guest]").forEach((button) => {
    button.disabled = !active?.guest_ready || submitting;
  });
  byId("cancel-job").hidden = !activeJob;
  byId("cancel-job").disabled = !token || submitting || active?.status !== "running";
  byId("stop-simulator").disabled = !token || submitting || active?.status !== "running";
}

function filterChecklist() {
  const rows = [...byId("checklist").querySelectorAll("[data-task-state]")];
  const onlyPending = byId("pending-only").checked;
  for (const row of rows) row.hidden = onlyPending && row.dataset.taskState === "done";
  byId("checklist-filter").hidden = rows.length === 0;
  byId("all-tasks-complete").hidden = !onlyPending || rows.length === 0 || rows.some(row => !row.hidden);
}

byId("pending-only").addEventListener("change", filterChecklist);

function renderWorkspace(rows) {
  const key = JSON.stringify(rows);
  if (key === lastSnapshot) return;
  lastSnapshot = key;
  const tasks = byId("checklist");
  const notes = byId("notes");
  tasks.replaceChildren();
  notes.replaceChildren();
  text("last-session", t("lastSessionInitial"));
  text("revision", "");
  byId("revision").hidden = true;
  byId("checklist-progress").hidden = true;
  for (const line of rows) {
    const task = /^\[([x ])\] #(\d+) (.+)$/.exec(line);
    const journal = /^journal (\d+)\/(\d+) (ready|unavailable)$/.exec(line);
    const progress = /^checklist-progress (\d+)\/(\d+)$/.exec(line);
    if (progress) {
      const done = Number(progress[1]), total = Number(progress[2]);
      const meter = byId("checklist-meter");
      meter.max = total || 1;
      meter.value = done;
      text("checklist-count", t("checklistCount", { done, total }));
      byId("checklist-progress").hidden = false;
    } else if (task) {
      const row = listItem(tasks, `#${task[2]} ${task[3]}`);
      row.dataset.taskState = task[1] === "x" ? "done" : "pending";
      if (task[1] === "x") {
        row.classList.add("muted");
        row.append(document.createTextNode(t("completed")));
      } else {
        const done = document.createElement("button");
        done.type = "button";
        done.className = "secondary";
        done.dataset.guest = "";
        done.textContent = t("markDone");
        done.setAttribute("aria-label", t("markDoneLabel", { task: task[3] }));
        done.addEventListener("click", () => send("done", task[2]));
        row.append(done);
      }
    } else if (journal) {
      text("state-health", journal[3] === "ready" ?
        t("recordCount", { count: journal[1], max: journal[2] }) : t("diskUnavailable"));
    } else if (line.startsWith("memory: ")) {
      listItem(notes, line.slice(8));
    } else if (line.startsWith("resume: ") && line !== "resume: no saved session") {
      text("last-session", line.slice(8));
    } else if (line.startsWith("checklist-version: ")) {
      text("revision", t("checklistVersion", { version: line.slice(19, 31) }));
      byId("revision").hidden = false;
    } else if (line === "state unavailable") {
      text("state-health", t("diskUnavailable"));
    }
  }
  if (rows.length === 0) text("state-health", t("stateInitial"));
  else if (!tasks.childElementCount) listItem(tasks, t("noTasks"));
  if (rows.length && !notes.childElementCount) listItem(notes, t("noNotes"));
  filterChecklist();
}

function renderSessions(sessions) {
  const key = JSON.stringify(sessions);
  if (key === lastSessions) return;
  lastSessions = key;
  const select = byId("resume-form").elements.session;
  const selected = select.value;
  select.replaceChildren();
  if (!sessions.length) {
    select.add(new Option(t("noSessions"), ""));
  } else {
    for (const entry of sessions) {
      const label = entry.state.split("/").at(-2) || entry.id;
      select.add(new Option(label, entry.id));
    }
    if (sessions.some((entry) => entry.id === selected)) select.value = selected;
  }
}

function simulationStartupText(job) {
  const startup = job?.simulation_startup;
  if (!startup) return "";
  const engine = startup.accelerator.toUpperCase();
  const params = { engine, seconds: number(startup.ready_seconds, 1) };
  if (startup.failure === "interrupted") return t("jobCancelled");
  if (startup.failure && startup.stage === "ready") return t("simAfterReadyFailed", params);
  if (startup.failure === "timeout") return t("simStartupTimeout", params);
  if (startup.failure) return t("simStartupFailed", params);
  if (startup.stage === "ready") {
    return t(job.simulation_ready || job.status !== "running" ? "simBootTiming" : "simGuestReady", params);
  }
  if (startup.stage === "control_socket_pending") return t("simSocketPending", params);
  if (startup.serial_tail_markers.some(marker => marker.startsWith("cloud_init"))) return t("simCloudSetup", params);
  if (startup.serial_tail_markers.includes("kernel")) return t("simKernelBoot", params);
  return t("simGuestPending", params);
}


function trainingDuration(seconds) {
  if (seconds < 60) return t("durationSeconds", {value: number(seconds, 0)});
  return t("durationMinutesSeconds", {minutes: number(Math.floor(seconds / 60), 0), seconds: number(seconds % 60, 0)});
}

function renderJob(job) {
  const oldPrepared = active?.prepared;
  active = job;
  const titles = { "robot-install": "jobBuild", "robot-iso": "jobIso",
    "robot-import": "jobImport", "robot-workspace": "jobWorkspace",
    "robot-grow": "jobGrow", "robot-checklist": "jobChecklist", training: "jobTraining",
    "training-package": "jobTrainingPackage",
    "model-server": "modelServerName", simulation: job?.interactive_simulation ? "simulatorJob" : "simCheck",
    ubuntu: "jobUbuntu" };
  const statuses = { running: "jobRunning", cancelling: "jobStopping", cancelled: "jobCancelled",
    done: "jobDone", error: "jobFailed" };
  text("run-title", t(job ? titles[job.kind] : "latestRun"));
  text("job-status", t(job ? statuses[job.status] : "jobIdle", { code: job?.exit_code }));
  text("artifacts", job ? t("artifactPaths", { files: job.artifacts, log: job.log }) : "");
  const progress = job?.progress;
  const updates = [];
  const trainingStage = { preparation: "trainerPreparation", baseline: "trainerBaseline", optimizing: "trainerOptimizing",
    evaluation: "trainerEvaluation", reload: "trainerReload", complete: "trainerComplete" };
  const progressMeter = byId("training-step-progress");
  progressMeter.hidden = !progress?.total_steps;
  if (progress?.phase) updates.push(t(trainingStage[progress.phase]));
  else if (job?.kind === "training" && job.status === "running" && !progress) updates.push(t("trainerWaiting"));
  if (progress?.total_steps) {
    if (progressMeter.max !== progress.total_steps) progressMeter.max = progress.total_steps;
    if (progressMeter.value !== progress.optimizer_steps) progressMeter.value = progress.optimizer_steps;
    updates.push(t("trainingStepCount", {done: progress.optimizer_steps, total: progress.total_steps}));
    if (progress.epoch !== undefined) updates.push(t("trainingLoss", {epoch: progress.epoch, loss: number(progress.loss, 6)}));
    if (progress.optimizer_elapsed_ms > 0) {
      const rate = progress.input_tokens * 1000 / progress.optimizer_elapsed_ms;
      updates.push(t("trainingTokenRate", {value: number(rate, 1)}));
    }
  } else if (progress?.epoch !== undefined) {
    updates.push(t("trainingProgress", {
      epoch: progress.epoch, steps: progress.steps, loss: number(progress.loss, 6),
    }));
  }
  if (job?.status === "running" && progress?.phase === "optimizing" && progress.optimizer_steps < progress.total_steps) {
    const estimate = progress.optimizer_estimate;
    if (estimate) {
      updates.push(t("trainingEta", {
        low: trainingDuration(estimate.earliest_seconds), high: trainingDuration(estimate.latest_seconds),
      }));
    } else {
      updates.push(t(progress.optimizer_estimate_stale ? "trainingEtaStale" : "trainingEtaWaiting"));
    }
  }
  if (progress?.checkpoint_step) updates.push(t("durableStep", { step: progress.checkpoint_step }));
  const simulationProgress = simulationStartupText(job);
  if (simulationProgress) updates.push(simulationProgress);
  const stage = updates.join(" · ");
  if (byId("job-progress").textContent !== stage) text("job-progress", stage);
  if (job?.image && job.status === "done" && !training.image.value) {
    training.image.value = job.image;
    schedulePreflight("training", "simulation", "skills");
  }
  if (job?.prepared !== oldPrepared) schedulePreflight("prepared");
  byId("start-import").hidden = !job?.prepared || job.status !== "done";
  byId("open-model-server").hidden = !job?.dashboard;
  const log = byId("job-log");
  if (job && log.textContent !== job.output) {
    const follow = log.scrollHeight - log.scrollTop - log.clientHeight < 45;
    log.textContent = job.output;
    if (follow) log.scrollTop = log.scrollHeight;
  }
  const report = byId("run-report");
  report.hidden = !job?.result;
  if (job?.result) report.href = `/api/report/${job.id}`;
  byId("startup-report-link").hidden = !job?.simulation_startup;
  if (job?.simulation_startup) byId("startup-report").href = `/api/startup/${job.id}`;
  const feedback = job?.feedback || "";
  const guestMessage = {
    "probe: denied": "isolationPassed", "probe: failed": "isolationFailed",
    "state disk full": "diskFull", "state unavailable": "diskError",
    "save uncertain; restart to check disk": "saveUncertain",
    "already done": "alreadyDone", "unknown task": "unknownTask",
  };
  const message = guestMessage[feedback] ? t(guestMessage[feedback]) :
    feedback.replace(/^saved #/, t("savedPrefix")).replace(/^ticks: /, t("ticksPrefix"));
  if (consoleFeedback.textContent !== message) consoleFeedback.textContent = message;
  consoleFeedback.classList.toggle("error", ["diskFull", "diskError", "saveUncertain"].includes(guestMessage[feedback]));
  finishConsoleWrite(job, feedback);
  renderWorkspace(job?.snapshot || []);
  updateButtons();
  document.dispatchEvent(new Event("studio-job"));
}

function finishConsoleWrite(job, feedback) {
  const pending = pendingConsoleWrite;
  if (!pending) return;
  const sameJob = job?.id === pending.id && job.status === "running";
  if (sameJob && (job.console_attempt < pending.attempt || job.console_attempt === pending.attempt && !job.guest_ready)) return;
  if (sameJob && job.console_attempt === pending.attempt && feedback.startsWith("saved #")
      && pending.input.value === pending.value) {
    pending.input.value = "";
  }
  pendingConsoleWrite = null;
}

function renderStatus(value) {
  renderSessions(value.sessions);
  renderModelServers(value.model_servers || []);
  renderTrainingSessions(value.training_sessions || []);
  byId("use-training-package").hidden = !value.training_package;
  renderJob(value.job);
}

async function tick() {
  const revision = statusRevision;
  try {
    if (submitting) return;
    const value = await api("/api/status");
    if (revision !== statusRevision) return;
    latestStatus = value;
    renderStatus(value);
  } catch (error) {
    if (revision === statusRevision) notice(t("connectionLost", { message: error.message }), true);
  } finally {
    setTimeout(tick, ["running", "cancelling"].includes(active?.status) ? 650 : 1700);
  }
}

async function submit(path, body, message) {
  ++statusRevision;
  submitting = true;
  updateButtons();
  notice("");
  try {
    const result = await api(path, body);
    if (result.kind) renderJob(result);
    else if (active) active.guest_ready = false;
    notice(t(message));
    return result;
  } catch (error) {
    notice(error.message, true);
    return false;
  } finally {
    submitting = false;
    updateButtons();
  }
}

const start = (kind, fields = {}) => submit("/api/jobs", { kind, ...fields }, "jobAccepted");
function send(operation, value, form) {
  (form || consoleFeedbackHome).after(consoleFeedback);
  return submit("/api/console", { id: active.id, operation, value }, "consoleSent");
}

byId("robot-form").addEventListener("submit", (event) => {
  event.preventDefault();
  start(event.submitter?.value === "iso" ? "robot-iso" : "robot-install", {
    instructions: event.currentTarget.elements.instructions.value,
    checklist_language: studioLanguage,
  });
});
byId("import-iso").addEventListener("submit", (event) => {
  event.preventDefault();
  start("robot-import", { image: event.currentTarget.elements.image.value });
});
byId("start-import").addEventListener("click", () => {
  location.hash = "workspace";
  start("robot-workspace", { prepared: active.prepared });
});
byId("new-guest").addEventListener("click", () => start("robot-workspace", {
  instructions: byId("robot-form").elements.instructions.value,
  checklist_language: studioLanguage,
}));
byId("stop-guest").addEventListener("click", () => send("stop"));
byId("cancel-job").addEventListener("click", () => {
  submit("/api/jobs/cancel", { id: active.id }, "jobCancelRequested");
});
byId("resume-form").addEventListener("submit", (event) => {
  event.preventDefault();
  start("robot-workspace", { session: event.currentTarget.elements.session.value });
});
byId("resume-form").elements.session.addEventListener("change", updateButtons);
byId("grow-journal").addEventListener("click", () => {
  start("robot-grow", { session: byId("resume-form").elements.session.value });
});
byId("checklist-version-form").addEventListener("submit", (event) => {
  event.preventDefault();
  start("robot-checklist", { session: byId("resume-form").elements.session.value,
    instructions: event.currentTarget.elements.instructions.value });
});
document.querySelectorAll("[data-operation]").forEach((form) => form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = form.elements.value;
  const id = active.id;
  const value = input.value;
  const accepted = await send(form.dataset.operation, value, form);
  if (accepted) pendingConsoleWrite = { id, value, input, attempt: accepted.attempt };
}));
document.querySelectorAll("[data-command]").forEach((button) => button.addEventListener("click", () => send(button.dataset.command)));
const serverForm = byId("model-server-form");
const serverFields = serverForm.elements;
function renderModelServers(servers) {
  const signature = JSON.stringify(servers);
  if (signature === lastModelServers) return;
  lastModelServers = signature;
  const select = serverFields.resume;
  const previous = select.value;
  select.replaceChildren(new Option(t("newVm"), ""), ...servers.map(item =>
    new Option(`${t("gib", { value: item.ram })} · ${item.cpus} vCPU · ${item.id}`, item.id)));
  if (servers.some(item => item.id === previous)) select.value = previous;
  byId("model-server-create").disabled = Boolean(select.value);
}
const modelServerOptions = () => ({
  resume: serverFields.resume.value, ram: serverFields.ram.valueAsNumber,
  cpus: serverFields.cpus.valueAsNumber, disk: serverFields.disk.valueAsNumber, image: serverFields.image.value,
});
serverForm.addEventListener("input", () => schedulePreflight("model-server"));
serverFields.resume.addEventListener("change", () => {
  byId("model-server-create").disabled = Boolean(serverFields.resume.value);
  schedulePreflight("model-server");
});
serverForm.addEventListener("submit", (event) => {
  event.preventDefault();
  start("model-server", modelServerOptions());
});
byId("open-model-server").addEventListener("click", async () => {
  if (!active?.dashboard) return;
  const tab = window.open("about:blank", "_blank");
  if (tab) tab.opener = null;
  try {
    const link = await api("/api/model-server/link", { id: active.id });
    if (tab) tab.location.replace(link.url);
    else location.assign(link.url);
  } catch (error) {
    if (tab) tab.close();
    notice(error.message, true);
  }
});

byId("open-cluster-main").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  const tab = window.open("about:blank", "_blank");
  if (tab) tab.opener = null;
  button.disabled = true;
  text("cluster-open-status", t("clusterOpening"));
  try {
    const link = await api("/api/cluster/open", {});
    const target = new URL(link.url);
    const handoff = new URLSearchParams(target.hash.slice(1));
    handoff.set("lang", studioLanguage);
    target.hash = handoff.toString();
    if (tab) tab.location.replace(target.href);
    else location.assign(target.href);
    text("cluster-open-status", t("clusterOpened"));
  } catch (error) {
    if (tab) tab.close();
    text("cluster-open-status", t(error.message));
  } finally {
    button.disabled = false;
  }
});

let mcpNodeState = null;
let mcpNodeMessage = "";
function showMCPNodeMessage(message) {
  mcpNodeMessage = message;
  text("mcp-node-status", t(message));
}
function renderMCPNode() {
  text("mcp-node-status", t(mcpNodeMessage));
  byId("mcp-node-ready").hidden = !mcpNodeState;
  byId("mcp-node-stop").hidden = !mcpNodeState;
  text("mcp-node-start", t(mcpNodeState ? "mcpNodeCheck" : "mcpNodeStart"));
  byId("mcp-node-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    (studioLanguage === "ru" ? "CLUSTER-MCP.md" : "CLUSTER-MCP.en.md") + "#mcp-node";
  if (mcpNodeState) {
    byId("mcp-node-address").value = mcpNodeState.url;
    text("mcp-node-profile", t("mcpNodeProfile", {
      revision: mcpNodeState.profile.profile_revision,
      skills: mcpNodeState.skill_count,
      ready: mcpNodeState.ready_nodes,
    }));
  }
}
async function runMCPNodeAction(button, message, operation) {
  button.disabled = true;
  showMCPNodeMessage(message);
  try {
    await operation();
  } catch (error) {
    showMCPNodeMessage(error.message);
  } finally {
    button.disabled = false;
    renderMCPNode();
  }
}
byId("mcp-node-start").addEventListener("click", (event) => {
  runMCPNodeAction(event.currentTarget, "mcpNodeStarting", async () => {
    mcpNodeState = await api("/api/mcp-node/start", {});
    showMCPNodeMessage("mcpNodeReady");
  });
});
byId("mcp-node-stop").addEventListener("click", (event) => {
  runMCPNodeAction(event.currentTarget, "mcpNodeStopping", async () => {
    await api("/api/mcp-node/stop", {});
    mcpNodeState = null;
    byId("mcp-node-token").value = "";
    byId("mcp-token-fallback").hidden = true;
    showMCPNodeMessage("mcpNodeStopped");
  });
});
byId("mcp-node-copy").addEventListener("click", (event) => {
  runMCPNodeAction(event.currentTarget, "mcpNodeCreatingKey", async () => {
    const connection = await api("/api/mcp-node/connection", {});
    try {
      await navigator.clipboard.writeText(connection.token);
      showMCPNodeMessage("mcpNodeKeyCopied");
    } catch {
      const key = byId("mcp-node-token");
      byId("mcp-token-fallback").hidden = false;
      key.value = connection.token;
      key.focus();
      key.select();
      showMCPNodeMessage("mcpNodeKeySelect");
    }
  });
});
document.addEventListener("studio-language", renderMCPNode);
async function restoreMCPNode() {
  try {
    const result = await api("/api/mcp-node/status");
    if (result.node) {
      mcpNodeState = result.node;
      showMCPNodeMessage("mcpNodeReady");
      renderMCPNode();
    }
  } catch (error) {
    showMCPNodeMessage(error.message);
  }
}

let serviceNodeState = null;
let serviceNodeConfigured = false;
let serviceAttemptSharing = false;
let serviceCloudReview = false;
let serviceCloudProposals = false;
let serviceWorkerRoles = ["worker-one", "worker-two"];
const knownAgentRoles = new Set(serviceWorkerRoles);
let serviceNodeMessage = "";
let serviceTaskDraft = null;
let serviceTaskResult = null;
let cloudReviewResult = null;
let cloudReviewMessage = "";
let cloudReviewError = "";
let cloudReviewBusy = false;
let cloudProposals = null;
let cloudProposalError = "";
function renderServiceTask() {
  text("service-node-task-result", serviceTaskResult ? t(serviceTaskResult.message, { id: serviceTaskResult.id }) : "");
}
const serviceTaskForm = byId("service-node-task-form");
const cloudReviewForm = byId("cloud-review-task-form");
const cloudReviewWithdraw = byId("cloud-review-withdraw");
const cloudReviewClaims = byId("cloud-review-claims");
const cloudReviewClaimsText = byId("cloud-review-claims-text");
serviceTaskForm.addEventListener("submit", async event => {
  event.preventDefault();
  const button = byId("service-node-task");
  const title = serviceTaskForm.elements.title.value.trim();
  const description = serviceTaskForm.elements.description.value.trim();
  if (!title || !description) return;
  const share = serviceCloudReview && serviceTaskForm.elements.cloud_review.checked;
  const fingerprint = JSON.stringify([title, description, share]);
  if (serviceTaskDraft?.fingerprint !== fingerprint) {
    serviceTaskDraft = { fingerprint, request_id: crypto.randomUUID() };
  }
  button.disabled = true;
  serviceTaskResult = null;
  renderServiceTask();
  try {
    const task = await api("/api/service-node/task", { title, description, request_id: serviceTaskDraft.request_id,
      ...(share ? {cloud_review: true} : {}) });
    serviceTaskResult = { message: task.cloud_review ? "cloudReviewTaskCreated" : "serviceTaskCreated", id: task.id };
    serviceTaskDraft = null;
    serviceTaskForm.reset();
  } catch {
    serviceTaskResult = { message: "serviceTaskFailed" };
  } finally {
    button.disabled = false;
    renderServiceTask();
  }
});
let serviceNodeNetworkPool = "";
const serviceNetworkFailures = ["teamAttemptsStopQueue", "serviceNodeNetworkInvalid", "serviceNodeNetworkOverlap",
  "serviceNodeNetworkInspect", "serviceNodeNetworkFixed", "serviceNodeAddressPoolEmpty", "serviceNodeMemoryCheckPending"];

function renderServiceNode() {
  byId("team-status-panel").hidden = !serviceNodeConfigured;
  byId("github-evidence-panel").hidden = !serviceNodeConfigured;
  text("service-node-status", t(serviceNodeMessage));
  byId("service-node-network-options").hidden = serviceNodeConfigured;
  byId("service-node-network-active").hidden = !serviceNodeNetworkPool;
  text("service-node-network-active", serviceNodeNetworkPool ? t("serviceNodeNetworkCurrent", {range:serviceNodeNetworkPool}) : "");
  renderServiceTask();
  byId("service-node-check").hidden = !serviceNodeConfigured;
  byId("service-node-stop").hidden = !serviceNodeConfigured;
  byId("service-node-share-settings").hidden = !serviceNodeConfigured || serviceAttemptSharing;
  byId("service-node-workers").hidden = !serviceNodeConfigured;
  renderCloudReview();
  extendWorkerSelect(byId("service-node-role"), serviceWorkerRoles);
  extendWorkerSelect(byId("service-schedule-form").elements.role, serviceWorkerRoles);
  extendWorkerSelect(byId("agent-node-form").elements.role, new Set([...serviceWorkerRoles, ...knownAgentRoles]));
  byId("service-node-details").hidden = !serviceNodeState;
  byId("service-team-plan").hidden = !serviceNodeConfigured;
  byId("team-memory").hidden = !serviceNodeConfigured;
  byId("service-node-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    (studioLanguage === "ru" ? "SERVICE-NODE.md" : "SERVICE-NODE.en.md");
  if (serviceNodeState) {
    byId("service-node-address").value = serviceNodeState.task_mcp;
    text("service-node-scope", t("serviceNodeScope", { project: serviceNodeState.project }));
  }
}
function renderCloudReview() {
  byId("service-node-cloud-review").hidden = !serviceNodeConfigured;
  byId("cloud-review-setup").hidden = serviceCloudReview;
  byId("cloud-review-task-choice").hidden = !serviceCloudReview;
  byId("cloud-proposal-setup").hidden = !serviceCloudReview || serviceCloudProposals;
  cloudReviewForm.hidden = !serviceCloudReview || !serviceNodeState;
  for (const field of cloudReviewForm.elements) field.disabled = cloudReviewBusy;
  cloudReviewWithdraw.hidden = cloudReviewResult?.cloud_review !== true;
  cloudReviewClaims.hidden = !cloudReviewResult?.token_claims;
  cloudReviewClaimsText.value = cloudReviewResult?.token_claims ? JSON.stringify(cloudReviewResult.token_claims, null, 2) : "";
  const prepareSubmission = byId("cloud-prepare-submission");
  prepareSubmission.hidden = !serviceCloudProposals;
  prepareSubmission.disabled = cloudReviewBusy;
  const submissionId = cloudReviewResult?.token_claims?.submission_id || "";
  byId("cloud-submission-value").hidden = !submissionId;
  byId("cloud-submission-id").value = submissionId;
  const submissionStatus = byId("cloud-submission-status");
  submissionStatus.hidden = !submissionId;
  submissionStatus.textContent = submissionStatus.hidden ? "" : t("cloudSubmissionReady");
  text("cloud-review-status", cloudReviewError || t(cloudReviewMessage));
  byId("cloud-review-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    (studioLanguage === "ru" ? "CLOUD-REVIEW.md" : "CLOUD-REVIEW.en.md");
  renderCloudProposals();
}
function renderCloudProposals() {
  byId("cloud-proposal-read").hidden = !serviceCloudProposals || !cloudReviewResult?.id;
  byId("cloud-proposal-results").hidden = !cloudProposals && !cloudProposalError;
  const output = byId("cloud-proposal-list");
  output.replaceChildren();
  text("cloud-proposal-status", cloudProposalError || (cloudProposals
    ? t("cloudProposalCount", {count:cloudProposals.proposals.length}) + (cloudProposals.truncated ? " " + t("cloudProposalMore") : "") : ""));
  for (const report of cloudProposals?.proposals || []) {
    const item = listItem(output, report.summary);
    if (!report.source_current) item.appendChild(document.createElement("p")).textContent = t("cloudProposalSourceChanged");
    const details = item.appendChild(document.createElement("details"));
    details.appendChild(document.createElement("summary")).textContent = t("cloudProposalEvidence");
    const evidence = details.appendChild(document.createElement("ul"));
    for (const line of report.evidence) listItem(evidence, line);
    const checksum = details.appendChild(document.createElement("code"));
    checksum.textContent = report.receipt_sha256;
  }
}
async function inspectCloudReview(withdraw = false) {
  if (cloudReviewBusy || !cloudReviewForm.reportValidity()) return;
  const task_id = cloudReviewForm.elements.task_id.value;
  if (withdraw && cloudReviewResult?.id !== task_id) return;
  cloudReviewBusy = true;
  cloudReviewMessage = "cloudReviewChecking";
  cloudReviewError = "";
  renderCloudReview();
  try {
    cloudReviewResult = await api("/api/service-node/" + (withdraw ? "withdraw-cloud-review" : "cloud-visibility"), {task_id});
    cloudReviewMessage = cloudReviewResult.cloud_review ? "cloudReviewCurrentShared"
      : withdraw ? "cloudReviewWithdrawn" : "cloudReviewCurrentPrivate";
  } catch (error) {
    cloudReviewResult = null;
    cloudReviewError = error.message;
  } finally {
    cloudReviewBusy = false;
    renderCloudReview();
    byId("cloud-review-status").focus();
  }
}
cloudReviewForm.addEventListener("submit", event => {
  event.preventDefault();
  inspectCloudReview();
});
cloudReviewForm.elements.task_id.addEventListener("input", () => {
  cloudReviewResult = null;
  cloudReviewMessage = "";
  cloudReviewError = "";
  cloudProposals = null;
  cloudProposalError = "";
  renderCloudReview();
});
cloudReviewWithdraw.addEventListener("click", () => inspectCloudReview(true));
byId("cloud-proposal-read").addEventListener("click", async () => {
  if (cloudReviewBusy || !cloudReviewResult?.id) return;
  cloudReviewBusy = true;
  cloudProposals = null;
  cloudProposalError = t("cloudProposalReading");
  renderCloudReview();
  try {
    cloudProposals = await api("/api/service-node/cloud-proposals", {task_id:cloudReviewResult.id});
    cloudProposalError = "";
  } catch (error) {
    cloudProposalError = error.message;
  } finally {
    cloudReviewBusy = false;
    renderCloudReview();
    byId("cloud-proposal-status").focus();
  }
});
byId("cloud-prepare-submission").addEventListener("click", async () => {
  const taskId = cloudReviewResult?.id;
  if (cloudReviewBusy || !taskId) return;
  cloudReviewBusy = true;
  cloudReviewError = "";
  renderCloudReview();
  try {
    const prepared = await api("/api/service-node/prepare-cloud-submission", {task_id:taskId});
    if (cloudReviewResult?.id === taskId) cloudReviewResult = prepared;
  } catch (error) {
    cloudReviewError = error.message;
  } finally {
    cloudReviewBusy = false;
    renderCloudReview();
    if (cloudReviewError) byId("cloud-review-status").focus();
    else if (cloudReviewResult?.token_claims?.submission_id) byId("cloud-submission-status").focus();
  }
});
byId("cloud-review-copy-claims").addEventListener("click", async () => {
  if (cloudReviewClaims.hidden) return;
  try {
    await navigator.clipboard.writeText(cloudReviewClaimsText.value);
    cloudReviewMessage = "cloudReviewClaimsCopied";
    renderCloudReview();
  } catch {
    cloudReviewClaimsText.focus();
    cloudReviewClaimsText.select();
  }
});
function workerRoleLabel(role) {
  if (role === "worker-one") return t("serviceNodeWorkerOne");
  if (role === "worker-two") return t("serviceNodeWorkerTwo");
  return role || t("teamStatusWorkerUnknown");
}
function extendWorkerSelect(select, roles) {
  const existing = new Set([...select.options].map(option => option.value));
  for (const role of roles) {
    if (!existing.has(role)) select.add(new Option(workerRoleLabel(role), role));
  }
}
async function serviceNodeAction(action, message, execute) {
  const buttons = ["start", "check", "stop", "copy", "task", "share", "worker-add", "cloud-enable",
    "cloud-proposals-enable"].map(name => byId("service-node-" + name));
  serviceNodeMessage = message;
  renderServiceNode();
  buttons.forEach(button => { button.disabled = true; });
  try {
    await execute(action);
  } catch (error) {
    serviceNodeMessage = serviceNetworkFailures.includes(error.cause) ? error.cause : "serviceNodeUnavailable";
    if (action === "start" && ["serviceNodeAddressPoolEmpty","serviceNodeMemoryCheckPending"].includes(error.cause)) {
      const status = await api("/api/service-node/status").catch(() => null);
      if (status) {
        serviceNodeConfigured = status.configured;
        serviceNodeNetworkPool = status.network_pool || "";
      }
    }
    if (action === "enable-cloud-review" || action === "enable-cloud-proposals") cloudReviewError = error.message;
    if (action === "start" || action === "check") serviceNodeState = null;
  } finally {
    buttons.forEach(button => { button.disabled = false; });
    renderServiceNode();
    loadServiceWorkerResults();
    loadWorkerSchedules();
    document.dispatchEvent(new Event("studio-service-node-updated"));
  }
}
for (const [action, message] of [["start", "serviceNodeStarting"], ["check", "serviceNodeChecking"], ["stop", "serviceNodeStopping"]]) {
  byId("service-node-" + action).addEventListener("click", () => serviceNodeAction(action, message, async operation => {
    const pool = byId("service-node-network-pool").value.trim();
    const request = operation === "start" && !serviceNodeConfigured && pool ? {network_pool:pool} : {};
    const result = await api("/api/service-node/" + operation, request);
    serviceNodeConfigured = true;
    if (typeof result.network_pool === "string") serviceNodeNetworkPool = result.network_pool;
    if (typeof result.attempt_sharing === "boolean") serviceAttemptSharing = result.attempt_sharing;
    if (typeof result.cloud_review === "boolean") serviceCloudReview = result.cloud_review;
    if (typeof result.cloud_proposals === "boolean") serviceCloudProposals = result.cloud_proposals;
    if (Array.isArray(result.workers)) serviceWorkerRoles = result.workers;
    serviceNodeState = result.stopped ? null : result;
    serviceNodeMessage = result.stopped ? "serviceNodeStopped" : "serviceNodeReady";
    byId("service-node-token").value = "";
    byId("service-node-token-fallback").hidden = true;
  }));
}
byId("service-node-share").addEventListener("click", () =>
  serviceNodeAction("enable-attempt-sharing", "serviceNodeChecking", async operation => {
    const result = await api("/api/service-node/" + operation, {});
    serviceAttemptSharing = result.attempt_sharing === true;
    serviceNodeMessage = "teamAttemptsEnabled";
    byId("service-node-start").focus();
  }));
byId("service-node-cloud-enable").addEventListener("click", () => {
  cloudReviewError = "";
  serviceNodeAction("enable-cloud-review", "serviceNodeChecking", async operation => {
    const result = await api("/api/service-node/" + operation, {});
    serviceCloudReview = result.cloud_review === true;
    cloudReviewMessage = "cloudReviewEnableDone";
    serviceNodeMessage = "serviceNodeStopped";
    byId("cloud-review-status").focus();
  });
});
byId("service-node-cloud-proposals-enable").addEventListener("click", () => {
  cloudReviewError = "";
  serviceNodeAction("enable-cloud-proposals", "serviceNodeChecking", async operation => {
    const result = await api("/api/service-node/" + operation, {});
    serviceCloudProposals = result.cloud_proposals === true;
    cloudReviewMessage = "cloudProposalEnabled";
    serviceNodeMessage = "serviceNodeStopped";
    byId("cloud-review-status").focus();
  });
});
byId("service-node-worker-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const result = byId("service-node-worker-result");
  const role = form.elements.worker_id.value.trim();
  const locked = ["start", "check", "stop", "share", "worker-add", "cloud-enable"].map(name => byId("service-node-" + name));
  locked.forEach(button => { button.disabled = true; });
  result.textContent = t("teamWorkerRegistering");
  try {
    const roster = await api("/api/service-node/register-worker", {role});
    serviceWorkerRoles = roster.workers;
    renderServiceNode();
    byId("service-node-role").value = roster.worker;
    form.reset();
    result.textContent = t("teamWorkerRegistered", {role: roster.worker});
  } catch (error) {
    result.textContent = error.message;
  } finally {
    locked.forEach(button => { button.disabled = false; });
    result.focus();
  }
});
byId("service-node-copy").addEventListener("click", () => serviceNodeAction("connection", "", async operation => {
  const role = byId("service-node-role").value;
  const result = await api("/api/service-node/" + operation, { role });
  try {
    await navigator.clipboard.writeText(result.token);
    serviceNodeMessage = "serviceNodeKeyCopied";
  } catch {
    const key = byId("service-node-token");
    byId("service-node-token-fallback").hidden = false;
    key.value = result.token;
    key.focus();
    key.select();
    serviceNodeMessage = "serviceNodeKeySelect";
  }
}));
document.addEventListener("studio-language", renderServiceNode);
let serviceWorkerAttempts = [];
const serviceWorkerLabels = {
  awaiting_review: "serviceWorkerAwaiting",
  lease_lost: "serviceWorkerLost",
  lease_unconfirmed: "serviceWorkerLeaseUnconfirmed",
  runner_failed: "serviceWorkerFailed",
  runner_timeout: "serviceWorkerTimedOut",
  invalid_result: "serviceWorkerInvalid",
};
function renderServiceWorkerResults() {
  byId("service-agent-activity").hidden = !serviceNodeConfigured;
  byId("service-worker-empty").hidden = serviceWorkerAttempts.length > 0;
  byId("service-worker-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    (studioLanguage === "ru" ? "AGENT-WORKER.md" : "AGENT-WORKER.en.md");
  renderWorkerReceipts(byId("service-worker-results"), serviceWorkerAttempts);
}

function renderWorkerReceipts(list, attempts) {
  const expanded = new Set([...list.querySelectorAll("details[open]")].map(details => details.dataset.attempt));
  const seconds = new Intl.NumberFormat(studioLanguage, { maximumFractionDigits: 2 });
  const rows = attempts.map(attempt => {
    const row = document.createElement("li");
    const label = document.createElement("strong");
    const message = document.createElement("p");
    const role = workerRoleLabel(attempt.role);
    label.textContent = t("serviceWorkerReceiptLabel", { id: attempt.task_id.slice(0, 8), role });
    label.title = attempt.task_id;
    message.textContent = t(serviceWorkerLabels[attempt.status]);
    row.append(label, message);
    if (attempt.publication) {
      const publication = document.createElement("p");
      publication.textContent = t(attempt.publication.state === "stored" ? "agentReceiptShared" : "agentReceiptShareUnconfirmed");
      row.append(publication);
    }
    if (attempt.result?.summary) {
      const summary = document.createElement("small");
      summary.textContent = attempt.result.summary;
      row.append(summary);
    }
    const details = document.createElement("details");
    const toggle = document.createElement("summary");
    const id = document.createElement("code");
    const duration = document.createElement("p");
    details.dataset.attempt = attempt.attempt_id;
    details.open = expanded.has(attempt.attempt_id);
    toggle.textContent = t("serviceWorkerDetails");
    id.textContent = attempt.task_id;
    duration.textContent = t("serviceWorkerTime", { duration: seconds.format(attempt.elapsed_s) });
    details.append(toggle, id, duration);
    if (attempt.publication?.receipt_id) {
      const reference = document.createElement("code");
      reference.textContent = attempt.publication.receipt_id;
      details.append(document.createElement("br"), reference);
    }
    if (attempt.result?.evidence?.length) {
      const entries = document.createElement("ul");
      for (const evidence of attempt.result.evidence) {
        const entry = document.createElement("li");
        entry.textContent = evidence;
        entries.append(entry);
      }
      details.append(entries);
    }
    row.append(details);
    return row;
  });
  list.replaceChildren(...rows);
}
async function loadServiceWorkerResults() {
  if (!serviceNodeConfigured || document.hidden || byId("setup").hidden) return;
  try {
    const result = await api("/api/service-node/results");
    if (!byId("service-agent-activity").hidden && JSON.stringify(result.attempts) === JSON.stringify(serviceWorkerAttempts)) return;
    serviceWorkerAttempts = result.attempts;
    renderServiceWorkerResults();
  } catch {
    // Retain the most recent result when a read is temporarily unavailable.
  }
}
document.addEventListener("studio-language", renderServiceWorkerResults);
window.addEventListener("hashchange", loadServiceWorkerResults);
setInterval(loadServiceWorkerResults, 15000);

const schedule = byId("service-schedule");
const scheduleForm = byId("service-schedule-form");
const scheduleControl = byId("service-schedule-control");
const workerSchedules = new Map();
let scheduleBusy = false;
let scheduleError = "";

function renderWorkerSchedules({ fill = false } = {}) {
  schedule.hidden = !serviceNodeConfigured;
  byId("service-schedule-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    (studioLanguage === "ru" ? "AGENT-WORKER.md#подключите-своего-агента" : "AGENT-WORKER.en.md#connect-your-agent");
  const current = workerSchedules.get(scheduleForm.elements.role.value);
  if (fill) {
    scheduleForm.elements.runner.value = current?.settings?.runner ?? "";
    scheduleForm.elements.interval.value = current?.settings?.interval ?? 300;
  }
  const status = scheduleBusy ? "scheduleBusy" : current?.pending ? "schedulePending" :
    current?.active ? "scheduleActive" : current?.settings ? "scheduleInactive" : "scheduleUnconfigured";
  scheduleControl.hidden = !current?.settings;
  scheduleControl.textContent = t(current?.active && !current?.pending ? "schedulePause" : "scheduleResume");
  for (const control of scheduleForm.elements) control.disabled = scheduleBusy;
  text("service-schedule-status", scheduleError || t(status));
}

async function loadWorkerSchedules() {
  renderWorkerSchedules();
  if (!schedule.open || !serviceNodeConfigured || scheduleBusy) return;
  scheduleBusy = true;
  scheduleError = "";
  renderWorkerSchedules();
  try {
    const result = await api("/api/service-node/schedules");
    for (const record of result.schedules) workerSchedules.set(record.role, record);
    renderWorkerSchedules({ fill: true });
  } catch (error) {
    scheduleError = error.message;
  } finally {
    scheduleBusy = false;
    renderWorkerSchedules();
  }
}

async function changeWorkerSchedule(action) {
  const role = scheduleForm.elements.role.value;
  const data = { action, role };
  if (action === "configure") {
    data.runner = scheduleForm.elements.runner.value;
    data.interval = scheduleForm.elements.interval.valueAsNumber;
    data.timeout = workerSchedules.get(role)?.settings?.timeout ?? 600;
  }
  scheduleBusy = true;
  scheduleError = "";
  renderWorkerSchedules();
  try {
    const result = await api("/api/service-node/schedules", data);
    workerSchedules.set(role, result);
    renderWorkerSchedules({ fill: true });
  } catch (error) {
    scheduleError = error.message;
  } finally {
    scheduleBusy = false;
    renderWorkerSchedules();
  }
}

schedule.addEventListener("toggle", () => { if (schedule.open) loadWorkerSchedules(); });
scheduleForm.elements.role.addEventListener("change", () => {
  scheduleError = "";
  renderWorkerSchedules({ fill: true });
});
scheduleForm.addEventListener("submit", event => {
  event.preventDefault();
  changeWorkerSchedule("configure");
});
scheduleControl.addEventListener("click", () => {
  const current = workerSchedules.get(scheduleForm.elements.role.value);
  changeWorkerSchedule(current?.active && !current?.pending ? "pause" : "resume");
});
document.addEventListener("studio-language", () => {
  scheduleError = "";
  renderWorkerSchedules();
});

async function restoreServiceNode() {
  try {
    const result = await api("/api/service-node/status");
    serviceNodeConfigured = result.configured;
    serviceNodeNetworkPool = result.network_pool || "";
    serviceAttemptSharing = result.attempt_sharing === true;
    serviceCloudReview = result.cloud_review === true;
    serviceCloudProposals = result.cloud_proposals === true;
    if (Array.isArray(result.workers)) serviceWorkerRoles = result.workers;
    for (const role of result.agent_workers || []) knownAgentRoles.add(role);
    serviceNodeState = result.node;
    serviceNodeMessage = result.node ? "serviceNodeReady" : "";
    renderServiceNode();
    loadServiceWorkerResults();
    loadWorkerSchedules();
  } catch {
    // Resolution is available after the next manual start.
  }
}

const training = byId("training-form").elements;
const packageForm = byId("training-package-form");
const fileCopies = new Map();
const splitMessages = new Map();

function paintSplitStatus() {
  for (const [field, element] of [["train_jsonl", "train-file-status"], ["eval_jsonl", "eval-file-status"]]) {
    const message = splitMessages.get(field);
    text(element, message ? t(message.key, { name: message.name }) : "");
    byId(element).hidden = !message;
  }
}

async function copyTrainingFile(input) {
  const name = input.dataset.trainingFile;
  const record = packageForm.elements[name];
  const file = input.files[0];
  if (!file) return;
  const version = Symbol(name);
  fileCopies.set(name, version);
  record.value = "";
  schedulePreflight("training-package");
  try {
    if (!token) throw new Error("requestError");
    if (!file.name.toLowerCase().endsWith(".jsonl") || file.size < 1 || file.size > 16 * 1024 ** 2)
      throw new Error("training_file_size");
    splitMessages.set(name, { key: "trainingFileCopying" });
    paintSplitStatus();
    const response = await fetch("/api/training-inputs", {
      method: "PUT", headers: { "Content-Type": "application/octet-stream", "X-Studio-Token": token },
      body: file,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    if (fileCopies.get(name) !== version) return;
    record.value = result.path;
    splitMessages.set(name, { key: "trainingFileReady", name: file.name });
  } catch (error) {
    if (fileCopies.get(name) !== version) return;
    splitMessages.set(name, { key: error.message.startsWith("training_file_") ? error.message : "training_file_unavailable" });
  } finally {
    if (fileCopies.get(name) === version) {
      fileCopies.delete(name);
      paintSplitStatus();
      schedulePreflight("training-package");
    }
  }
}

for (const input of packageForm.querySelectorAll("[data-training-file]")) {
  input.addEventListener("change", () => copyTrainingFile(input));
  const name = input.dataset.trainingFile;
  packageForm.elements[name].addEventListener("input", () => {
    fileCopies.delete(name);
    splitMessages.delete(name);
    input.value = "";
    paintSplitStatus();
  });
}
const packageOptions = () => {
  const values = packageForm.elements;
  return {
    packages: values.packages.value, model_dir: values.model_dir.value, revision: values.revision.value.trim(),
    train_jsonl: values.train_jsonl.value, eval_jsonl: values.eval_jsonl.value,
    max_sequence_length: values.max_sequence_length.valueAsNumber, sft_epochs: values.sft_epochs.valueAsNumber,
    seed: values.seed.valueAsNumber,
  };
};
const resumeTraining = byId("resume-training-form");
const trainingSelection = resumeTraining.elements.resume;
const simulation = byId("sim-form");
const simulationOptions = value => value === "tcg" ? { accelerator: value } : {};
const trainingOptions = () => ({
  hypervisor: training.hypervisor.value, ram: training.ram.valueAsNumber, cpus: training.cpus.valueAsNumber,
  disk: training.disk.valueAsNumber, image: training.image.value, payload: training.payload.value, run: training.run.checked,
  checkpoint_every: training.run.checked ? training.checkpoint_every.valueAsNumber : 0,
});

function renderTrainingSessions(sessions) {
  const signature = JSON.stringify(sessions);
  if (signature === lastTrainingSessions) return;
  lastTrainingSessions = signature;
  const selection = trainingSelection.value;
  trainingSelection.replaceChildren(...sessions.map((item) => new Option(
    [t("durableStep", { step: item.step }), t("gib", { value: item.ram }), item.id].join(" · "), item.id,
  )));
  if (sessions.some((item) => item.id === selection)) trainingSelection.value = selection;
  resumeTraining.hidden = !sessions.length;
  if (trainingSelection.value) schedulePreflight("training-resume");
}

const preflightRequest = {
  build: () => ({ kind: "robot-install" }),
  iso: () => ({ kind: "robot-iso" }),
  guest: () => ({ kind: "robot-workspace" }),
  prepared: () => ({ kind: "robot-workspace", prepared: active?.prepared }),
  import: () => ({ kind: "robot-import", image: byId("import-iso").elements.image.value }),
  training: () => ({ kind: "training", ...trainingOptions() }),
  "training-package": () => ({ kind: "training-package", ...packageOptions() }),
  "training-resume": () => ({ kind: "training-resume", resume: trainingSelection.value }),
  "model-server": () => ({ kind: "model-server", ...modelServerOptions() }),
  simulation: () => ({ kind: "simulation", integrated: simulation.elements.integrated.checked,
    ...simulationOptions(simulation.elements.accelerator.value) }),
  skills: () => ({ kind: "simulation", live: true, ...simulationOptions(byId("skills-accelerator").value) }),
};

function schedulePreflight(...names) {
  if (!token) return;
  for (const name of names) {
    clearTimeout(pendingChecks.get(name));
    delete checks[name];
    const timer = setTimeout(() => refreshPreflight(name, timer), 180);
    pendingChecks.set(name, timer);
  }
  showPreflight();
}

async function refreshPreflight(name, timer) {
  let report;
  try {
    report = await api("/api/preflight", preflightRequest[name]());
  } catch (error) {
    report = { ready: false, problems: [{ message: error.message }] };
  }
  if (pendingChecks.get(name) !== timer) return;
  pendingChecks.delete(name);
  checks[name] = report;
  showPreflight();
}

function preflightMessage(item) {
  return (studioLanguage === "ru" ? item.message_ru : item.message_en) || item.message;
}

function showPreflight() {
  const explain = (name) => {
    const report = checks[name];
    if (!report) return t("checking");
    return report.ready ? t("preflightReady") : report.problems.map(preflightMessage).join(" ");
  };
  const updateHint = (id, summary) => {
    if (byId(id).textContent !== summary) text(id, summary);
  };
  const build = explain("build"), iso = explain("iso");
  updateHint("prereq-robot", build === iso ? build : t("disksAndIso", { build, iso }));
  for (const name of ["guest", "import", "training", "training-package", "model-server", "simulation"]) {
    updateHint(`prereq-${name}`, explain(name));
  }
  updateHint("prereq-skills", explain("skills"));
  updateHint("prereq-training-resume", explain("training-resume"));
  updateButtons();
}

function imageHint() {
  const vmware = training.hypervisor.value === "vmware";
  const path = vmware ? ".images/vmware/noble-server-cloudimg-amd64.img" : ".images/ubuntu-24.04-minimal-cloudimg-amd64.img";
  text("image-hint", t("defaultImage", { path }));
  byId("ubuntu-url").href = vmware ? "https://cloud-images.ubuntu.com/noble/current/" : "https://cloud-images.ubuntu.com/minimal/releases/noble/release/";
  training.run.disabled = vmware;
  if (vmware) training.run.checked = false;
  byId("training-checkpoints").hidden = !training.run.checked;
}
const ramPresets = document.querySelectorAll("[data-training-ram]");
function selectRamPreset() {
  for (const button of ramPresets) {
    button.setAttribute("aria-pressed", String(button.dataset.trainingRam === training.ram.value));
  }
}
for (const button of ramPresets) {
  button.addEventListener("click", () => {
    training.ram.value = button.dataset.trainingRam;
    selectRamPreset();
    schedulePreflight("training");
  });
}
training.ram.addEventListener("input", selectRamPreset);
training.hypervisor.addEventListener("change", imageHint);
training.run.addEventListener("change", () => {
  byId("training-checkpoints").hidden = !training.run.checked;
});
imageHint();
byId("training-form").addEventListener("input", () => schedulePreflight("training"));
byId("import-iso").addEventListener("input", () => schedulePreflight("import"));
byId("download-ubuntu").addEventListener("click", async () => {
  training.image.value = "";
  await start("ubuntu", { hypervisor: training.hypervisor.value });
});
byId("training-form").addEventListener("submit", (event) => {
  event.preventDefault();
  start("training", trainingOptions());
});
byId("training-package").addEventListener("toggle", event => {
  if (event.currentTarget.open) schedulePreflight("training-package");
});
packageForm.addEventListener("input", () => schedulePreflight("training-package"));
packageForm.addEventListener("submit", event => {
  event.preventDefault();
  start("training-package", packageOptions());
});
byId("use-training-package").addEventListener("click", () => {
  if (!latestStatus?.training_package) return;
  training.payload.value = latestStatus.training_package;
  training.payload.focus();
  schedulePreflight("training");
  notice(t("selectedTrainingPackage"));
});
trainingSelection.addEventListener("change", () => schedulePreflight("training-resume"));
resumeTraining.addEventListener("submit", (event) => {
  event.preventDefault();
  start("training-resume", { resume: trainingSelection.value });
});
simulation.elements.integrated.addEventListener("change", () => schedulePreflight("simulation"));
simulation.elements.accelerator.addEventListener("change", () => schedulePreflight("simulation"));
byId("skills-accelerator").addEventListener("change", () => schedulePreflight("skills"));
simulation.addEventListener("submit", (event) => {
  event.preventDefault();
  start("simulation", { model: simulation.elements.model.checked, integrated: simulation.elements.integrated.checked,
    ...simulationOptions(simulation.elements.accelerator.value) });
});

function renderHost(host) {
  text("host-info", t("hostDetail", { host: host.platform, cpu: host.cpus,
    ram: gib(host.available_bytes), disk: gib(host.free_disk_bytes) }));
  const status = host.kvm_status || (host.kvm ? "available" : "unavailable");
  const help = { available: "kvmAvailable", missing: "kvmMissing", permission_denied: "kvmDenied",
    unavailable: "kvmUnavailable" }[status];
  const kvm = byId("host-kvm");
  kvm.textContent = help ? t(help) : "";
  kvm.hidden = !help;
  byId("download-host").disabled = false;
  const tools = byId("host-tools");
  tools.replaceChildren();
  for (const [name, found] of Object.entries({
    "Linux x86-64": host.supported, "KVM": host.kvm, "OVMF": host.firmware, ...host.tools,
    [t("ubuntuForQemu")]: host.qemu_image, [t("ubuntuForVmware")]: host.vmware_image,
  })) {
    const row = listItem(tools, name);
    row.append(document.createTextNode(t(found ? "available" : "missing")));
  }
}

async function diagnose() {
  try {
    const result = await api("/api/setup");
    token = result.token;
    restoreMCPNode();
    restoreServiceNode();
    if (!location.hash && panels.includes(result.panel) && result.panel !== "setup") {
      location.replace(`#${result.panel}`);
    }
    latestHost = result.diagnostics;
    renderHost(latestHost);
    schedulePreflight(...Object.keys(preflightRequest).filter((name) =>
      (name !== "training-resume" || trainingSelection.value) &&
      (name !== "training-package" || byId("training-package").open)));
  } catch (error) {
    notice(error.message, true);
  }
}
byId("check-host").addEventListener("click", diagnose);
byId("download-host").addEventListener("click", () => {
  if (!latestHost) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(latestHost, null, 2) + "\n"], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "robot-system-host-report.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
});
diagnose();
tick();

function renderBenchmarks(data) {
  const body = byId("bench-body");
  body.replaceChildren();
  for (const run of data.lora) {
    const row = body.insertRow();
    for (const value of [
      run.model.split("/").at(-1) + (run.dependency_set ? " · " + t("beta") : ""),
      t("gib", { value: run.ram_gib }), t("seconds", { value: number(run.elapsed_ms / 1000, 3) }),
      number(run.input_tokens / (run.elapsed_ms / 1000)), gib(run.peak_rss_kib * 1024),
      t("heldout", { before: run.heldout_before.correct, after: run.heldout_after.correct,
        total: run.heldout_after.examples }),
      `${number(run.heldout_before.loss, 4)} → ${number(run.heldout_after.loss, 4)}`,
    ]) row.insertCell().textContent = value;
  }
}
api("/benchmarks.json").then((data) => {
  latestBenchmarks = data;
  renderBenchmarks(data);
}).catch((error) => notice(t("benchmarkError", { message: error.message }), true));

document.querySelectorAll("[data-language]").forEach((button) => button.addEventListener("click", () => {
  applyStudioLanguage(button.dataset.language);
  try {
    localStorage.setItem(studioLanguageKey, studioLanguage);
  } catch {
    // The current tab still retains its locale without local storage.
  }
  lastSessions = lastModelServers = lastSnapshot = lastTrainingSessions = "";
  if (latestStatus) {
    renderSessions(latestStatus.sessions);
    renderModelServers(latestStatus.model_servers || []);
    renderTrainingSessions(latestStatus.training_sessions || []);
  }
  renderJob(active);
  paintSplitStatus();
  if (latestHost) renderHost(latestHost);
  if (latestBenchmarks) renderBenchmarks(latestBenchmarks);
  imageHint();
  showPreflight();
  document.dispatchEvent(new Event("studio-language"));
}));
