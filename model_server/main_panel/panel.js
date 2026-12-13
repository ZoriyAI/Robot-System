"use strict";

const strings = {
  en: {
    title: "Cluster nodes", description: "Connect a Model Server or a bot on a remote machine.",
    add: "Add Node", unlock: "Main operator key", connect: "Open panel", empty: "Add a Node to start serving a model through Main.",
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
  },
  ru: {
    title: "Ноды кластера", description: "Подключите Model Server или бота на другой машине.",
    add: "Добавить ноду", unlock: "Ключ оператора Main", connect: "Открыть панель",
    empty: "Добавьте ноду, чтобы её модель стала доступна через Main.",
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
  },
};

const element = id => document.getElementById(id);
const form = element("node-form");
const dialog = element("enrollment");
let language = "en";
let operatorKey = "";
let lastFleet = [];
let observedKey = "";
let currentBot = "";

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
  lastFleet = nodes;
  const text = strings[language];
  const rows = nodes.map(node => {
    const row = document.createElement("li");
    row.className = "node";
    row.dataset.ready = node.ready;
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
    const state = document.createElement("span");
    state.className = "node-status";
    state.textContent = node.ready ? (node.active ? text.busy : text.connected) : text.pending;
    const controls = document.createElement("div");
    controls.className = "node-controls";
    controls.append(state);
    if (node.assistant) {
      const chatButton = document.createElement("button");
      chatButton.type = "button";
      chatButton.textContent = text.chat;
      chatButton.disabled = !node.ready;
      chatButton.addEventListener("click", () => openChat(node.id));
      controls.append(chatButton);
    }
    row.append(who, controls);
    return row;
  });
  element("node-list").replaceChildren(...rows);
  element("empty").hidden = rows.length > 0;
}

function renderKey() {
  element("seen").hidden = observedKey === "";
  element("seen").textContent = observedKey ? strings[language].observed + " · " + observedKey : "";
}

function updateMode() {
  const bot = form.elements.mode.value === "bot";
  element("bot-role").hidden = !bot;
  form.elements.bot_role.disabled = !bot;
}

function openChat(node) {
  currentBot = node;
  element("chat-title").textContent = node;
  element("chat-status").textContent = "";
  element("chat-answer").textContent = "";
  element("chat").showModal();
  element("chat-message").focus();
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
    const { nodes, identities } = await manage("/manage/nodes");
    const options = identities.map(name => new Option(name, name));
    form.elements.identity.replaceChildren(...options);
    renderNodes(nodes);
    element("unlock").hidden = true;
    element("fleet").hidden = false;
    element("open-add").hidden = false;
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
