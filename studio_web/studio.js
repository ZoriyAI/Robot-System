"use strict";

const byId = (id) => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const number = (value, digits = 1) => new Intl.NumberFormat("ru-RU", { maximumFractionDigits: digits }).format(value);
const gib = (bytes) => bytes === null ? "неизвестно" : `${number(bytes / (1024 ** 3))} ГиБ`;
let token;
let active;
let submitting = false;
let statusRevision = 0;
let lastSessions = "";
let lastModelServers = "";
let lastSnapshot = "";
const checks = {};
const pendingChecks = new Map();

function notice(message, error = false) {
  const region = byId("notice");
  region.textContent = message;
  region.hidden = !message;
  region.classList.toggle("error", error);
}

async function api(path, value) {
  const response = await fetch(path, value === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Studio-Token": token },
    body: JSON.stringify(value),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Ошибка запроса");
  return data;
}

function section() {
  const target = ["#setup", "#workspace", "#tools"].includes(location.hash) ? location.hash : "#setup";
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
}

function renderWorkspace(rows) {
  const key = JSON.stringify(rows);
  if (key === lastSnapshot) return;
  lastSnapshot = key;
  const tasks = byId("checklist");
  const notes = byId("notes");
  tasks.replaceChildren();
  notes.replaceChildren();
  text("last-session", "Здесь появится последнее сохранённое состояние.");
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
      text("checklist-count", `${done} из ${total}`);
      byId("checklist-progress").hidden = false;
    } else if (task) {
      const row = listItem(tasks, `#${task[2]} ${task[3]}`);
      if (task[1] === "x") {
        row.classList.add("muted");
        row.append(document.createTextNode("Выполнено"));
      } else {
        const done = document.createElement("button");
        done.type = "button";
        done.className = "secondary";
        done.dataset.guest = "";
        done.textContent = "Готово";
        done.setAttribute("aria-label", `Отметить выполненной задачу ${task[3]}`);
        done.addEventListener("click", () => send("done", task[2]));
        row.append(done);
      }
    } else if (journal) {
      text("state-health", journal[3] === "ready" ?
        `Записей на диске ${journal[1]} из ${journal[2]}` : "Диск рабочего состояния недоступен.");
    } else if (line.startsWith("memory: ")) {
      listItem(notes, line.slice(8));
    } else if (line.startsWith("resume: ") && line !== "resume: no saved session") {
      text("last-session", line.slice(8));
    } else if (line.startsWith("checklist-version: ")) {
      text("revision", `Версия чек-листа ${line.slice(19, 31)}`);
      byId("revision").hidden = false;
    } else if (line === "state unavailable") {
      text("state-health", "Диск рабочего состояния недоступен.");
    }
  }
  if (rows.length === 0) text("state-health", "Состояние читается с диска после запуска гостя.");
  else if (!tasks.childElementCount) listItem(tasks, "В журнале пока нет задач.");
  if (rows.length && !notes.childElementCount) listItem(notes, "Пока нет заметок.");
}

function renderSessions(sessions) {
  const key = JSON.stringify(sessions);
  if (key === lastSessions) return;
  lastSessions = key;
  const select = byId("resume-form").elements.session;
  const selected = select.value;
  select.replaceChildren();
  if (!sessions.length) {
    select.add(new Option("Сохранённых сессий пока нет", ""));
  } else {
    for (const entry of sessions) {
      const label = entry.state.split("/").at(-2) || entry.id;
      select.add(new Option(label, entry.id));
    }
    if (sessions.some((entry) => entry.id === selected)) select.value = selected;
  }
}

function renderJob(job) {
  const oldPrepared = active?.prepared;
  active = job;
  const titles = { "robot-install": "Сборка Robot X", "robot-iso": "Сборка ISO Robot X",
    "robot-import": "Установка из ISO", "robot-workspace": "Сессия Robot X",
    "robot-grow": "Перенос журнала", "robot-checklist": "Новая версия чек-листа",
    training: "Учебная VM", "model-server": "Сервер моделей", simulation: "Проверка симулятора", ubuntu: "Подготовка Ubuntu" };
  text("run-title", job ? titles[job.kind] : "Последний запуск");
  text("job-status", job ? { running: "В работе", cancelling: "Остановка", cancelled: "Отменено",
    done: "Готово", error: `Ошибка (${job.exit_code})` }[job.status] : "Ожидание");
  text("artifacts", job ? `Файлы ${job.artifacts} · лог ${job.log}` : "");
  const progress = job?.progress;
  const stage = progress ? `Эпоха ${progress.epoch} · шагов ${progress.steps} · текущий loss ${number(progress.loss, 6)}` : "";
  if (byId("job-progress").textContent !== stage) text("job-progress", stage);
  if (job?.image && job.status === "done" && !training.image.value) {
    training.image.value = job.image;
    schedulePreflight("training", "simulation");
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
  const feedback = job?.feedback || "";
  const guestMessage = {
    "probe: denied": "Изоляция подтверждена. Гостевой пользовательский процесс не прочитал память ядра.",
    "probe: failed": "Проверка изоляции завершилась ошибкой.",
    "state disk full": "Журнал заполнен. Текущий диск сохранён. Для новых записей откройте новую сессию.",
    "state unavailable": "Гость не смог прочитать или записать журнал.",
    "already done": "Эта задача уже выполнена.",
    "unknown task": "Гость не нашёл задачу.",
  };
  text("guest-feedback", guestMessage[feedback] ||
    feedback.replace(/^saved #/, "Записано в диск #").replace(/^ticks: /, "Тиков гостя: "));
  renderWorkspace(job?.snapshot || []);
  updateButtons();
}

async function tick() {
  const revision = statusRevision;
  try {
    if (submitting) return;
    const value = await api("/api/status");
    if (revision !== statusRevision) return;
    renderSessions(value.sessions);
    renderModelServers(value.model_servers || []);
    renderJob(value.job);
  } catch (error) {
    if (revision === statusRevision) notice(`Связь со Studio прервана. ${error.message}`, true);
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
    notice(message);
    return true;
  } catch (error) {
    notice(error.message, true);
    return false;
  } finally {
    submitting = false;
    updateButtons();
  }
}

const start = (kind, fields = {}) => submit("/api/jobs", { kind, ...fields }, "Запуск принят. Результат появится в журнале.");
const send = (operation, value) => submit("/api/console", { id: active.id, operation, value }, "Команда отправлена в гостевую систему.");

byId("robot-form").addEventListener("submit", (event) => {
  event.preventDefault();
  start(event.submitter?.value === "iso" ? "robot-iso" : "robot-install", {
    instructions: event.currentTarget.elements.instructions.value,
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
byId("new-guest").addEventListener("click", () => start("robot-workspace", { instructions: byId("robot-form").elements.instructions.value }));
byId("stop-guest").addEventListener("click", () => send("stop"));
byId("cancel-job").addEventListener("click", () => {
  submit("/api/jobs/cancel", { id: active.id }, "Отменяем запуск. Журнал и созданные файлы сохраняются.");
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
  if (await send(form.dataset.operation, form.elements.value.value)) form.reset();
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
  select.replaceChildren(new Option("Новая виртуальная машина", ""), ...servers.map(item =>
    new Option(`${item.ram} ГиБ · ${item.cpus} vCPU · ${item.id}`, item.id)));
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

const training = byId("training-form").elements;
const simulation = byId("sim-form");
const trainingOptions = () => ({
  hypervisor: training.hypervisor.value, ram: training.ram.valueAsNumber, cpus: training.cpus.valueAsNumber,
  disk: training.disk.valueAsNumber, image: training.image.value, payload: training.payload.value, run: training.run.checked,
});

const preflightRequest = {
  build: () => ({ kind: "robot-install" }),
  iso: () => ({ kind: "robot-iso" }),
  guest: () => ({ kind: "robot-workspace" }),
  prepared: () => ({ kind: "robot-workspace", prepared: active?.prepared }),
  import: () => ({ kind: "robot-import", image: byId("import-iso").elements.image.value }),
  training: () => ({ kind: "training", ...trainingOptions() }),
  "model-server": () => ({ kind: "model-server", ...modelServerOptions() }),
  simulation: () => ({ kind: "simulation", integrated: simulation.elements.integrated.checked }),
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

function showPreflight() {
  const explain = (name) => {
    const report = checks[name];
    if (!report) return "Проверяем готовность…";
    return report.ready ? "Готово к запуску." : report.problems.map(item => item.message).join(" ");
  };
  const updateHint = (id, summary) => {
    if (byId(id).textContent !== summary) text(id, summary);
  };
  const build = explain("build"), iso = explain("iso");
  updateHint("prereq-robot", build === iso ? build : `Диски: ${build} ISO: ${iso}`);
  for (const name of ["guest", "import", "training", "model-server", "simulation"]) {
    updateHint(`prereq-${name}`, explain(name));
  }
  updateButtons();
}

function imageHint() {
  const vmware = training.hypervisor.value === "vmware";
  const path = vmware ? ".images/vmware/noble-server-cloudimg-amd64.img" : ".images/ubuntu-24.04-minimal-cloudimg-amd64.img";
  text("image-hint", `Стандартный путь ${path}`);
  byId("ubuntu-url").href = vmware ? "https://cloud-images.ubuntu.com/noble/current/" : "https://cloud-images.ubuntu.com/minimal/releases/noble/release/";
  training.run.disabled = vmware;
  if (vmware) training.run.checked = false;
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
imageHint();
byId("training-form").addEventListener("input", () => schedulePreflight("training"));
byId("training-form").addEventListener("change", () => schedulePreflight("training"));
byId("import-iso").addEventListener("input", () => schedulePreflight("import"));
byId("download-ubuntu").addEventListener("click", async () => {
  training.image.value = "";
  await start("ubuntu", { hypervisor: training.hypervisor.value });
});
byId("training-form").addEventListener("submit", (event) => {
  event.preventDefault();
  start("training", trainingOptions());
});
simulation.elements.integrated.addEventListener("change", () => schedulePreflight("simulation"));
simulation.addEventListener("submit", (event) => {
  event.preventDefault();
  start("simulation", { model: simulation.elements.model.checked, integrated: simulation.elements.integrated.checked });
});

async function diagnose() {
  try {
    const result = await api("/api/setup");
    token = result.token;
    if (!location.hash && ["workspace", "tools"].includes(result.panel)) {
      location.replace(`#${result.panel}`);
    }
    const host = result.diagnostics;
    text("host-info", `${host.platform} · ${host.cpus} CPU · доступно ${gib(host.available_bytes)} RAM · свободно ${gib(host.free_disk_bytes)} на диске.`);
    const tools = byId("host-tools");
    tools.replaceChildren();
    for (const [name, found] of Object.entries({
      "Linux x86-64": host.supported, "KVM": host.kvm, "OVMF": host.firmware, ...host.tools,
      "Образ Ubuntu для QEMU": host.qemu_image, "Образ Ubuntu для VMware": host.vmware_image,
    })) {
      const row = listItem(tools, name);
      row.append(document.createTextNode(found ? "Доступно" : "Отсутствует"));
    }
    schedulePreflight(...Object.keys(preflightRequest));
  } catch (error) {
    notice(error.message, true);
  }
}
byId("check-host").addEventListener("click", diagnose);
diagnose();
tick();

api("/benchmarks.json").then((data) => {
  const body = byId("bench-body");
  for (const run of data.lora) {
    const row = body.insertRow();
    for (const value of [
      run.model.split("/").at(-1) + (run.dependency_set ? " · бета" : ""), `${run.ram_gib} ГиБ`, `${number(run.elapsed_ms / 1000, 3)} с`,
      number(run.input_tokens / (run.elapsed_ms / 1000)), gib(run.peak_rss_kib * 1024),
      `${run.heldout_before.correct} → ${run.heldout_after.correct} из ${run.heldout_after.examples}`,
      `${number(run.heldout_before.loss, 4)} → ${number(run.heldout_after.loss, 4)}`,
    ]) row.insertCell().textContent = value;
  }
}).catch((error) => notice(`Ошибка чтения замеров. ${error.message}`, true));
