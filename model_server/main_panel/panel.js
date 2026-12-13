"use strict";

const strings = {
  en: {
    title: "Cluster nodes", description: "Connect a Model Server or a bot on a remote machine.",
    add: "Add Node", unlock: "Main operator key", connect: "Open panel", empty: "Connect your first computer that runs a model. Use Add Node to get started.",
    close: "Close", details: "Node details", verify: "Verify SSH key", ready: "Check model", mode: "Node mode",
    modelMode: "Serve a model through Main.", botMode: "Set up a ZeroClaw assistant with a model.", nodeId: "Node name",
    address: "Node IP address", port: "SSH port", user: "SSH user", identity: "SSH identity on Main", model: "Model ID",
    workerKey: "Node inference key", revision: "Deployment SHA-256", scan: "Read Node key",
    trusted: "Trusted fingerprint from the Node console",
    pinHelp: "Run ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub in the provider console.",
    attach: "Verify and add Node", role: "Bot role", engineer: "Cluster engineer", reviewer: "Release verifier",
    working: "Checking the Node…", connected: "Ready", busy: "Serving a request", pending: "Checking or reconnecting",
    unavailable: "Main could not complete this request.", observed: "Observed key", tokens: "context tokens",
    chat: "Talk to bot", prompt: "Message", send: "Send to bot", thinking: "Waiting for the bot…",
    pause: "Pause for maintenance", resume: "Resume service", paused: "Paused", finishing: "Finishing active work",
    pauseNote: "New Main requests will go to an available replica. Active requests can finish here.",
    resumeNote: "Main will send requests to this node once its health check passes.",
    allowOutage: "I can pause access to this model through Main.", lastNode: "No other ready node serves this model.",
    jobs: "Background jobs", jobsHelp: "Queue an inference request and return later for the result.",
    jobNode: "Node and model", jobTokens: "Output token limit", jobPrompt: "Prompt", jobSubmit: "Queue request",
    jobHistory: "Job history", jobReceipt: "Job receipt", jobCancel: "Cancel queued job",
    jobsNewer: "Newer jobs", jobsOlder: "Older jobs",
    queued: "Waiting for the Node", running: "Running", completed: "Completed", failed: "Failed",
    cancelled: "Cancelled", interrupted: "Outcome unknown. Review before submitting another attempt.",
    worker_refused: "The Node refused the request. Check the selected model and its limits.",
    response_too_large: "The Node's response exceeded the saved receipt limit.",
    invalid_worker_response: "Main could not read the Node's response.", empty_worker_answer: "The model returned an empty answer.",
    diagnostics: "Download diagnostic report", probeMs: "Last health check", reportSaved: "Diagnostic report prepared.",
    nodeLocation: "Node location", unspecified: "Unspecified", local: "Local", cloud: "Cloud",
    jobsPlacement: "Where this job may run", selectedPlacement: "Only the selected Node",
    localPlacement: "Local Nodes only", jobPlacementHelp: "A local-only job needs a Node marked Local in Main.",
    awaitingLocalNode: "Waiting for the selected Node to be marked Local.",
    handoffError: "Open the cluster panel from Studio again to sign in.",
    publicKeyHelp: "Connection key for the destination machine",
    copyKeyHelp: "Add this line to the destination user's authorized SSH keys. Use it for Main's tunnel. SSH command and shell sessions are disabled for this key.",
    copyPublicKey: "Copy public key", copiedPublicKey: "Public key copied.",
  },
  ru: {
    title: "Ноды кластера", description: "Подключите Model Server или бота на другой машине.",
    add: "Добавить ноду", unlock: "Ключ оператора Main", connect: "Открыть панель",
    empty: "Подключите первый компьютер, на котором работает модель. Для начала нажмите «Добавить ноду».",
    close: "Закрыть", details: "Параметры ноды", verify: "Проверка SSH-ключа", ready: "Проверка модели", mode: "Режим ноды",
    modelMode: "Модель доступна через Main.", botMode: "Готовый помощник ZeroClaw с моделью.", nodeId: "Имя ноды",
    address: "IP-адрес ноды", port: "Порт SSH", user: "Пользователь SSH", identity: "SSH-ключ на Main", model: "ID модели",
    workerKey: "Ключ доступа к модели", revision: "SHA-256 развёртывания", scan: "Прочитать ключ ноды",
    trusted: "Проверенный отпечаток из консоли ноды",
    pinHelp: "В консоли провайдера выполните ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub.",
    attach: "Проверить и добавить ноду", role: "Роль бота", engineer: "Инженер кластера", reviewer: "Инженер проверки релизов",
    working: "Проверяем ноду…", connected: "Готова", busy: "Выполняет запрос", pending: "Проверка или переподключение",
    unavailable: "Main не смог завершить запрос.", observed: "Полученный отпечаток", tokens: "токенов контекста",
    chat: "Открыть чат", prompt: "Сообщение", send: "Отправить боту", thinking: "Ждём ответ бота…",
    pause: "Приостановить для обслуживания", resume: "Вернуть в работу", paused: "Приостановлена", finishing: "Завершает текущую работу",
    pauseNote: "Main направит новые запросы на доступную реплику. Текущие запросы завершатся на этой ноде.",
    resumeNote: "Main снова будет направлять запросы на эту ноду, когда она пройдёт проверку.",
    allowOutage: "Я согласен временно приостановить доступ к этой модели через Main.", lastNode: "Других готовых нод с этой моделью нет.",
    jobs: "Фоновые задачи", jobsHelp: "Поставьте запрос в очередь и вернитесь за результатом позже.",
    jobNode: "Нода и модель", jobTokens: "Лимит токенов ответа", jobPrompt: "Запрос", jobSubmit: "Поставить в очередь",
    jobHistory: "История задач", jobReceipt: "Задача", jobCancel: "Отменить задачу в очереди",
    jobsNewer: "Новые задачи", jobsOlder: "Более ранние задачи",
    queued: "Ждёт ноду", running: "Выполняется", completed: "Завершена", failed: "Ошибка",
    cancelled: "Отменена", interrupted: "Результат неизвестен. Проверьте задачу перед новым запуском.",
    worker_refused: "Нода отклонила запрос. Проверьте выбранную модель и её ограничения.",
    response_too_large: "Ответ ноды превысил допустимый размер записи.",
    invalid_worker_response: "Main не смог прочитать ответ ноды.", empty_worker_answer: "Модель вернула пустой ответ.",
    diagnostics: "Скачать отчёт диагностики", probeMs: "Последняя проверка", reportSaved: "Отчёт диагностики готов.",
    nodeLocation: "Расположение ноды", unspecified: "Не указано", local: "Локальная", cloud: "Облачная",
    jobsPlacement: "Где можно выполнять задачу", selectedPlacement: "Только выбранная нода",
    localPlacement: "Только локальные ноды", jobPlacementHelp: "Для локальной задачи нужна нода с отметкой «Локальная» в Main.",
    awaitingLocalNode: "Задача ждёт, пока выбранную ноду снова отметят как локальную.",
    handoffError: "Откройте панель кластера из Studio ещё раз, чтобы войти.",
    publicKeyHelp: "Ключ подключения для выбранного компьютера",
    copyKeyHelp: "Добавьте эту строку в разрешённые ключи SSH на выбранном компьютере. Ключ предназначен для туннеля Main. SSH-команды и вход в оболочку для него отключены.",
    copyPublicKey: "Скопировать открытый ключ", copiedPublicKey: "Открытый ключ скопирован.",
  },
};

const routingReasons = {
  en: {
    checking: "Checking Node", stale: "Health check expired", unreachable: "Node unreachable",
    credential_denied: "Node refused its key", worker_unavailable: "Model Server unavailable",
    model_missing: "Selected model unavailable", invalid_response: "Invalid Node response", queued: "Serving and queued",
  },
  ru: {
    checking: "Проверка ноды", stale: "Проверка устарела", unreachable: "Нода недоступна по сети",
    credential_denied: "Нода отклонила ключ", worker_unavailable: "Model Server недоступен",
    model_missing: "Выбранная модель недоступна", invalid_response: "Некорректный ответ ноды", queued: "Выполняет запрос, есть очередь",
  },
};

const element = id => document.getElementById(id);
const form = element("node-form");
const dialog = element("enrollment");
let language = "en";
let operatorKey = "";
let publicKeys = {};
let lastFleet = [];
let observedKey = "";
let currentBot = "";
let maintenanceChoice = null;
let jobRequest = null;
let openJobId = "";
let jobHistorySignature = "";
let jobCursors = [null];
let nextJobCursor = null;

function translate(next) {
  language = next;
  document.documentElement.lang = next;
  element("english").setAttribute("aria-pressed", next === "en");
  element("russian").setAttribute("aria-pressed", next === "ru");
  for (const node of document.querySelectorAll("[data-text]")) node.textContent = strings[next][node.dataset.text];
  renderNodes(lastFleet);
  renderKey();
}

async function manage(path, body) {
  const headers = { Authorization: "Bearer " + operatorKey };
  const options = { headers, cache: "no-store" };
  if (body) {
    options.method = "POST";
    options.body = JSON.stringify(body);
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, options);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error?.message || strings[language].unavailable);
  return payload;
}

function renderNodes(nodes) {
  const previousFocus = document.activeElement?.dataset.nodeControl;
  lastFleet = nodes;
  const text = strings[language];
  const rows = nodes.map(node => {
    const row = document.createElement("li");
    row.className = "node";
    row.dataset.ready = node.ready;
    row.dataset.maintenance = node.maintenance;
    const who = document.createElement("div");
    const title = document.createElement("strong");
    const model = document.createElement("small");
    title.textContent = node.id;
    const size = node.context_window === null ? "" : " · " + node.context_window.toLocaleString(language) + " " + text.tokens;
    const compute = node.assistant?.compute?.selected;
    const role = node.assistant?.role === "cluster-engineer" ? text.engineer
      : node.assistant?.role === "release-verifier" ? text.reviewer : "";
    model.textContent = (node.mode === "bot" ? "Bot Node" : "Model Server") + " · " + node.model + size +
      (compute ? " · " + compute.toUpperCase() : "") + (role ? " · " + role : "");
    who.append(title, model);
    if (typeof node.last_probe_duration_ms === "number") {
      const probe = document.createElement("small");
      probe.className = "node-probe";
      probe.textContent = text.probeMs + " · " + node.last_probe_duration_ms.toLocaleString(language) +
        (language === "ru" ? " мс" : " ms");
      who.append(probe);
    }
    const location = document.createElement("div");
    location.className = "node-location";
    const locationLabel = document.createElement("label");
    const locationChoice = document.createElement("select");
    locationChoice.id = node.id + "-location";
    locationChoice.dataset.nodeControl = node.id + "-location";
    locationLabel.htmlFor = locationChoice.id;
    locationLabel.textContent = text.nodeLocation;
    locationChoice.replaceChildren(...["unspecified", "local", "cloud"].map(value => new Option(text[value], value)));
    locationChoice.value = node.location ?? "unspecified";
    locationChoice.addEventListener("change", async () => {
      locationChoice.disabled = true;
      let failure;
      try {
        await manage("/manage/nodes/location", { node: node.id, location: locationChoice.value });
      } catch (error) {
        failure = error.message;
      } finally {
        await refresh();
        if (failure) element("fleet-status").textContent = failure;
        locationChoice.disabled = false;
      }
    });
    location.append(locationLabel, locationChoice);
    who.append(location);
    const state = document.createElement("span");
    state.className = "node-status";
    state.textContent = node.maintenance ? (node.active ? text.finishing : text.paused)
      : routingReasons[language][node.routing_reason] ??
        (node.ready ? (node.active ? text.busy : text.connected) : text.pending);
    const controls = document.createElement("div");
    controls.className = "node-controls";
    controls.append(state);
    if (node.assistant) {
      const chatButton = document.createElement("button");
      chatButton.type = "button";
      chatButton.dataset.nodeControl = node.id + "-chat";
      chatButton.textContent = text.chat;
      chatButton.disabled = !node.ready;
      chatButton.addEventListener("click", () => openChat(node.id));
      controls.append(chatButton);
    }
    const maintenanceButton = document.createElement("button");
    maintenanceButton.type = "button";
    maintenanceButton.dataset.nodeControl = node.id + "-maintenance";
    maintenanceButton.textContent = node.maintenance ? text.resume : text.pause;
    maintenanceButton.addEventListener("click", () => openMaintenance(node));
    controls.append(maintenanceButton);
    row.append(who, controls);
    return row;
  });
  element("node-list").replaceChildren(...rows);
  element("empty").hidden = rows.length > 0;
  if (previousFocus) document.querySelector(`[data-node-control="${CSS.escape(previousFocus)}"]`)?.focus();
}

function renderKey() {
  element("seen").hidden = observedKey === "";
  element("seen").textContent = observedKey ? strings[language].observed + " · " + observedKey : "";
}

function updateMode() {
  const bot = form.elements.mode.value === "bot";
  element("bot-role").hidden = !bot;
  form.elements.bot_role.disabled = !bot;
  const key = publicKeys[form.elements.identity.value];
  element("connection-help").hidden = !key;
  const limits = bot ? ',permitopen="127.0.0.1:42618",permitlisten="127.0.0.1:18792"' : "";
  const tunnelOptions = 'command="/bin/false",restrict,port-forwarding,permitopen="127.0.0.1:8788"';
  element("connection-key").textContent = key ? tunnelOptions + limits + " " + key : "";
  element("copy-key-status").textContent = "";
}

function openChat(node) {
  currentBot = node;
  element("chat-title").textContent = node;
  element("chat-status").textContent = "";
  element("chat-answer").textContent = "";
  element("chat").showModal();
  element("chat-message").focus();
}

function openMaintenance(node) {
  const text = strings[language];
  const enabled = !node.maintenance;
  const outage = enabled && !lastFleet.some(peer => peer.id !== node.id && peer.model === node.model && peer.ready);
  maintenanceChoice = { node: node.id, enabled };
  element("maintenance-title").textContent = enabled ? text.pause : text.resume;
  element("maintenance-submit").textContent = enabled ? text.pause : text.resume;
  element("maintenance-node").textContent = node.id + " · " + node.model;
  element("maintenance-description").textContent = enabled ? (outage ? text.lastNode + " " + text.pauseNote : text.pauseNote)
    : text.resumeNote;
  element("outage-choice").hidden = !outage;
  element("allow-outage").checked = false;
  element("allow-outage").required = outage;
  element("maintenance-status").textContent = "";
  element("maintenance").showModal();
}

async function refresh() {
  if (!operatorKey) return;
  try {
    const data = await manage("/manage/nodes");
    renderNodes(data.nodes);
    element("fleet-status").textContent = "";
    return data;
  } catch (error) {
    element("fleet-status").textContent = error.message;
    return null;
  }
}

element("english").addEventListener("click", () => translate("en"));
element("russian").addEventListener("click", () => translate("ru"));
element("unlock").addEventListener("submit", async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  const feedback = element("unlock-status");
  button.disabled = true;
  operatorKey = element("operator-key").value.trim();
  try {
    const { nodes, identities, identity_public_keys: keys, background_jobs: jobs } = await manage("/manage/nodes");
    publicKeys = keys || {};
    const options = identities.map(name => new Option(name, name));
    form.elements.identity.replaceChildren(...options);
    renderNodes(nodes);
    element("unlock").hidden = true;
    element("fleet").hidden = false;
    element("open-add").hidden = false;
    element("open-jobs").hidden = !jobs;
    element("download-diagnostics").hidden = false;
    element("open-add").focus();
    element("operator-key").value = "";
  } catch (error) {
    operatorKey = "";
    feedback.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

element("open-add").addEventListener("click", () => {
  observedKey = "";
  renderKey();
  element("submit-status").textContent = "";
  updateMode();
  dialog.showModal();
  form.elements.node.focus();
});
element("close").addEventListener("click", () => dialog.close());
dialog.addEventListener("close", () => { form.elements.worker_key.value = ""; });
for (const [id, button] of [["enrollment", "submit"], ["chat", "chat-submit"]]) {
  element(id).addEventListener("cancel", event => { if (element(button).disabled) event.preventDefault(); });
}
form.addEventListener("change", updateMode);
element("copy-connection-key").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(element("connection-key").textContent);
    element("copy-key-status").textContent = strings[language].copiedPublicKey;
  } catch {
    const field = document.createRange();
    field.selectNodeContents(element("connection-key"));
    getSelection().removeAllRanges();
    getSelection().addRange(field);
  }
});
for (const name of ["host", "ssh_port"]) {
  form.elements[name].addEventListener("input", () => {
    observedKey = "";
    renderKey();
  });
}
element("scan").addEventListener("click", async event => {
  const button = event.currentTarget;
  if (!form.elements.host.reportValidity() || !form.elements.ssh_port.reportValidity()) return;
  button.disabled = true;
  element("submit-status").textContent = strings[language].working;
  try {
    const found = await manage("/manage/nodes/scan", { host: form.elements.host.value,
      ssh_port: Number(form.elements.ssh_port.value) });
    observedKey = found.fingerprint;
    renderKey();
    element("submit-status").textContent = "";
    form.elements.fingerprint.focus();
  } catch (error) {
    element("submit-status").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = element("submit");
  const message = element("submit-status");
  const data = Object.fromEntries(new FormData(form));
  data.ssh_port = Number(data.ssh_port);
  button.disabled = true;
  element("close").disabled = true;
  message.textContent = strings[language].working;
  try {
    await manage("/manage/nodes", data);
    dialog.close();
    form.reset();
    await refresh();
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
    element("close").disabled = false;
  }
});
element("chat-close").addEventListener("click", () => element("chat").close());
element("download-diagnostics").addEventListener("click", async event => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const report = await manage("/manage/diagnostics");
    const data = new Blob([JSON.stringify(report, null, 2) + "\n"], {type: "application/json"});
    const url = URL.createObjectURL(data);
    const download = document.createElement("a");
    download.href = url;
    download.download = "robot-system-cluster-diagnostics.json";
    download.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    element("fleet-status").textContent = strings[language].reportSaved;
  } catch (error) {
    element("fleet-status").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
async function refreshJobs() {
  if (!element("jobs").open) return;
  try {
    const cursor = jobCursors.at(-1);
    const route = cursor ? "/manage/jobs?before=" + encodeURIComponent(cursor) : "/manage/jobs";
    const { jobs, next_before } = await manage(route);
    if (cursor !== jobCursors.at(-1)) return;
    nextJobCursor = next_before;
    element("jobs-newer").hidden = jobCursors.length === 1;
    element("jobs-older").hidden = next_before === null;
    const sign = JSON.stringify([language, jobs]);
    if (sign !== jobHistorySignature) {
      const rows = jobs.map(job => {
        const row = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = [job.model, strings[language][job.status], job.id.slice(0, 8)].join(" · ");
        button.addEventListener("click", () => {
          openJobId = job.id;
          refreshJobs();
        });
        row.appendChild(button);
        return row;
      });
      element("jobs-list").replaceChildren(...rows);
      jobHistorySignature = sign;
    }
    const id = openJobId;
    if (id) {
      const result = await manage("/manage/jobs/" + id);
      if (id !== openJobId) return;
      element("job-detail").hidden = false;
      element("job-id").textContent = result.id;
      const state = result.awaiting_local_node ? strings[language].awaitingLocalNode : strings[language][result.status];
      if (element("job-state").textContent !== state) element("job-state").textContent = state;
      const detail = result.result?.answer ?? strings[language][result.result?.reason] ?? "";
      element("job-result").textContent = detail;
      element("job-result").hidden = !detail;
      element("job-cancel").hidden = result.status !== "queued";
    }
  } catch (error) {
    element("jobs-notice").textContent = error.message;
  }
}

element("open-jobs").addEventListener("click", () => {
  updateJobNodes();
  element("jobs").showModal();
  refreshJobs();
});
function updateJobNodes() {
  const localOnly = element("jobs-placement").value === "local_only";
  const eligible = lastFleet.filter(node => !localOnly || node.location === "local");
  const nodes = eligible.map(node => new Option(node.id + " · " + node.model, node.id));
  const previous = element("jobs-node").value;
  element("jobs-node").replaceChildren(...nodes);
  if (nodes.some(option => option.value === previous)) element("jobs-node").value = previous;
  element("jobs-submit").disabled = nodes.length === 0;
}
element("jobs-placement").addEventListener("change", updateJobNodes);
element("jobs-close").addEventListener("click", () => element("jobs").close());
element("jobs-older").addEventListener("click", () => {
  if (nextJobCursor === null || jobCursors.at(-1) === nextJobCursor) return;
  jobCursors.push(nextJobCursor);
  refreshJobs();
});
element("jobs-newer").addEventListener("click", () => {
  if (jobCursors.length === 1) return;
  jobCursors.pop();
  refreshJobs();
});
element("jobs-form").addEventListener("submit", async event => {
  event.preventDefault();
  const node = lastFleet.find(candidate => candidate.id === element("jobs-node").value);
  if (!node) return;
  const prompt = element("jobs-prompt");
  const payload = { node: node.id, model: node.model, prompt: prompt.value,
    max_tokens: Number(element("jobs-tokens").value), placement: element("jobs-placement").value };
  const signature = JSON.stringify(payload);
  if (jobRequest?.signature !== signature) jobRequest = { signature, id: crypto.randomUUID() };
  const button = element("jobs-submit");
  button.disabled = true;
  element("jobs-node").disabled = true;
  element("jobs-placement").disabled = true;
  element("jobs-notice").textContent = "";
  try {
    const result = await manage("/manage/jobs", { request_id: jobRequest.id, ...payload });
    openJobId = result.id;
    jobCursors = [null];
    if (prompt.value === payload.prompt) prompt.value = "";
    jobRequest = null;
    await refreshJobs();
  } catch (error) {
    element("jobs-notice").textContent = error.message;
  } finally {
    element("jobs-node").disabled = false;
    element("jobs-placement").disabled = false;
    updateJobNodes();
  }
});
element("job-cancel").addEventListener("click", async () => {
  try {
    await manage("/manage/jobs/cancel", { id: openJobId });
  } catch (error) {
    element("jobs-notice").textContent = error.message;
  }
  await refreshJobs();
});
element("maintenance-close").addEventListener("click", () => element("maintenance").close());
element("maintenance").addEventListener("cancel", event => {
  if (element("maintenance-submit").disabled) event.preventDefault();
});
element("maintenance-form").addEventListener("submit", async event => {
  event.preventDefault();
  const { node, enabled } = maintenanceChoice;
  const button = element("maintenance-submit");
  button.disabled = true;
  element("maintenance-close").disabled = true;
  try {
    await manage("/manage/nodes/maintenance", { node, enabled, allow_outage: element("allow-outage").checked });
    element("maintenance").close();
    await refresh();
    document.querySelector(`[data-node-control="${CSS.escape(node + "-maintenance")}"]`)?.focus();
  } catch (error) {
    element("maintenance-status").textContent = error.message;
    const fleet = await refresh();
    if (enabled && fleet && !fleet.nodes.some(peer => peer.id !== node &&
        peer.model === lastFleet.find(current => current.id === node)?.model && peer.ready)) {
      element("outage-choice").hidden = false;
      element("allow-outage").required = true;
    }
  } finally {
    button.disabled = false;
    element("maintenance-close").disabled = false;
  }
});
element("chat-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = element("chat-submit");
  const status = element("chat-status");
  button.disabled = true;
  element("chat-close").disabled = true;
  status.textContent = strings[language].thinking;
  element("chat-answer").textContent = "";
  try {
    const reply = await manage("/manage/nodes/chat", {
      node: currentBot, message: element("chat-message").value,
    });
    element("chat-answer").textContent = reply.answer;
    status.textContent = "";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
    element("chat-close").disabled = false;
  }
});
setInterval(refresh, 4000);
setInterval(refreshJobs, 3200);

async function openFromStudio() {
  const fragment = new URLSearchParams(location.hash.slice(1));
  const ticket = fragment.get("studio");
  if (!ticket) return;
  history.replaceState(null, "", location.pathname);
  if (fragment.get("lang") === "ru") translate("ru");
  try {
    const response = await fetch("/manage/panel-handoff", {method:"POST", cache:"no-store",
      headers:{"Content-Type":"application/json"}, body:JSON.stringify({ticket})});
    if (!response.ok) throw new Error("main_handoff_invalid");
    const data = await response.json();
    element("operator-key").value = data.operator_key;
    element("unlock").requestSubmit();
  } catch {
    element("unlock-status").textContent = strings[language].handoffError;
  }
}
openFromStudio();
