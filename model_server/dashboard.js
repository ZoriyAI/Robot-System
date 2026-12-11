"use strict";

const by = id => document.getElementById(id);
const source = new Map([...document.querySelectorAll("[data-ru]")].map(node => [node, node.textContent]));
const labels = new Map([...document.querySelectorAll("[data-ru-label]")].map(node => [node, node.getAttribute("aria-label")]));
let russian = navigator.language.toLowerCase().startsWith("ru");
let snapshot = null, cardSignature = "", secret = "", apiKey = "", connectedId = "";
let sending = false, sequence = 0;
const t = (en, ru) => russian ? ru : en;
const show = (node, value) => { if (node.textContent !== value) node.textContent = value; };
const gib = n => Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 1 }).format(n / 2**30)
  + t(" GiB", " ГиБ");
const assign = (id, message) => show(by(id), message);

try {
  secret = new URLSearchParams(location.hash.slice(1)).get("access") || sessionStorage.getItem("robot-model-access") || "";
  if (location.hash) history.replaceState(null, "", location.pathname);
  if (secret) sessionStorage.setItem("robot-model-access", secret);
} catch {
  // Access still works from the current tab when the browser disallows session storage.
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "X-Model-Token": secret, ...options.headers } });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || data.error || response.statusText);
  return data;
}

function locale() {
  document.documentElement.lang = russian ? "ru" : "en";
  assign("language", t("RU", "EN"));
  by("language").setAttribute("aria-label", t("Русский", "English"));
  for (const [node, original] of source) show(node, russian ? node.dataset.ru : original);
  for (const [node, original] of labels) node.setAttribute("aria-label", russian ? node.dataset.ruLabel : original);
  paint();
}

async function refresh() {
  if (!secret) return;
  const revision = ++sequence;
  try {
    const next = await api("/manage/status");
    if (revision !== sequence) return;
    snapshot = next;
    by("workspace").hidden = false;
    by("gate").hidden = true;
    by("threads").max = next.threads;
    if (+by("threads").value > next.threads) by("threads").value = next.threads;
    paint();
  } catch (error) {
    if (revision !== sequence) return;
    if (!snapshot) {
      by("gate").hidden = false;
      assign("message", error.message);
    } else {
      assign("message", t("Connection interrupted. Checking again.", "Связь прервалась. Повторяем проверку."));
    }
  }
}

function entry(item, action, title, disabled, key) {
  const row = document.createElement("li");
  row.className = "model-row";
  row.dataset.model = item.id;
  const text = document.createElement("div");
  const name = document.createElement("strong");
  name.textContent = item.name;
  const size = document.createElement("div");
  size.className = "muted";
  size.textContent = gib(item.bytes) + (item.architecture ? " · " + item.architecture : "");
  text.append(name, size);
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = title;
  button.className = "secondary";
  button.disabled = disabled;
  button.setAttribute("aria-label", title + " · " + item.name);
  button.addEventListener("click", () => submit(action, key()));
  row.append(text, button);
  return row;
}

function cards(status, locked) {
  const stored = new Set(status.models.map(item => item.id));
  const key = JSON.stringify([russian, status.models, status.catalog, status.active?.id, locked]);
  if (key === cardSignature) return;
  cardSignature = key;
  const library = status.models.map(item => {
    const active = item.id === status.active?.id;
    return entry(item, "activate", active ? t("Active", "Активна") : t("Activate", "Активировать"), locked || active,
      () => ({ id: item.id, context: +by("context").value, threads: +by("threads").value }));
  });
  if (!library.length) {
    const empty = document.createElement("li");
    empty.className = "muted";
    empty.textContent = t("Choose a model from the catalog or upload a file.", "Выберите модель из каталога или загрузите GGUF.");
    library.push(empty);
  }
  by("library").replaceChildren(...library);
  by("catalog").replaceChildren(...status.catalog.map(item => {
    const installed = stored.has(item.id);
    return entry(item, "download", installed ? t("On disk", "На диске") : t("Download", "Скачать"),
      installed || locked, () => ({ id: item.id }));
  }));
}

function jobText(job) {
  if (!job) return "";
  if (job.state === "error") return job.message;
  if (job.state === "done") return t("Operation completed.", "Операция завершена.");
  return {
    queued: t("Starting…", "Запускаем…"),
    transfer: t("Transferring and hashing GGUF files…", "Переносим и проверяем файлы GGUF…"),
    verify: t("Checking GGUF format…", "Проверяем формат GGUF…"),
    drain: t("Waiting for the active request…", "Ожидаем завершения текущего запроса…"),
    stop: t("Stopping the previous engine…", "Останавливаем прежний движок…"),
    memory: t("Checking available RAM…", "Проверяем свободную RAM…"),
    load: t("Loading weights into the CPU engine…", "Загружаем веса в CPU‑движок…"),
    warm: t("Checking a streaming answer…", "Проверяем потоковый ответ…"),
  }[job.phase] || "";
}

function paint() {
  if (!snapshot) return;
  const { active, job, memory, threads } = snapshot;
  const locked = sending || job?.state === "running";
  assign("resources", [gib(memory.MemTotal), threads + " vCPU", gib(memory.MemAvailable) + t(" available", " доступно")].join(" · "));
  assign("active", active ? active.name : t("No model running", "Модель остановлена"));
  assign("operation", jobText(job));
  by("operation").classList.toggle("warn", job?.state === "error");
  const progress = by("progress");
  progress.hidden = !locked || !job?.total;
  progress.max = job?.total || 1;
  progress.value = job?.done || 0;
  by("stop").disabled = locked || !active;
  by("connect").disabled = locked || !active;
  by("upload").querySelector('button[type="submit"]').disabled = locked;
  if (connectedId !== active?.id) {
    apiKey = "";
    by("connection").hidden = true;
  }
  cards(snapshot, locked);
}

async function submit(action, values) {
  if (sending) return;
  sending = true;
  assign("message", "");
  paint();
  try {
    await api("/manage/" + action, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(values) });
    await refresh();
  } catch (error) {
    assign("message", error.message);
  } finally {
    sending = false;
    paint();
  }
}

function connection() {
  const active = snapshot?.active;
  if (!active || !apiKey || active.id !== connectedId) return;
  const baseURL = location.origin + "/v1";
  const models = { [active.id]: { name: active.name, limit: { context: active.context, output: Math.min(active.context / 2, 1024) } } };
  const name = "Robot-System Model Server";
  const config = { $schema: "https://opencode.ai/config.json", model: "robot-cpu/" + active.id };
  if (by("version").value === "1") {
    config.provider = { "robot-cpu": { name, npm: "@ai-sdk/openai-compatible",
      options: { baseURL, apiKey: "{env:ROBOT_MODEL_API_KEY}" }, models } };
  } else {
    config.providers = { "robot-cpu": { name, package: "@opencode/ai/providers/openai-compatible",
      env: ["ROBOT_MODEL_API_KEY"], settings: { baseURL }, models } };
  }
  assign("config", JSON.stringify(config, null, 2));
  by("connection").hidden = false;
}

async function copy(value) {
  try {
    await navigator.clipboard.writeText(value);
    assign("message", t("Copied.", "Скопировано."));
  } catch {
    assign("message", t("This browser blocked clipboard access.", "Браузер запретил доступ к буферу обмена."));
  }
}

by("gate").addEventListener("submit", async event => {
  event.preventDefault();
  secret = event.currentTarget.elements.access.value.trim();
  try { sessionStorage.setItem("robot-model-access", secret); } catch { /* tab memory remains available */ }
  assign("message", "");
  await refresh();
});
by("language").addEventListener("click", () => { russian = !russian; locale(); });
by("stop").addEventListener("click", () => submit("stop", {}));
by("version").addEventListener("change", connection);
by("connect").addEventListener("click", async () => {
  try {
    const result = await api("/manage/connect");
    connectedId = result.active.id;
    apiKey = result.key;
    connection();
  } catch (error) {
    assign("message", error.message);
  }
});
by("copy-config").addEventListener("click", () => copy(by("config").textContent));
by("copy-key").addEventListener("click", () => copy(apiKey));
const upload = by("upload");
upload.elements.file.addEventListener("change", () => {
  if (!upload.elements.slug.value && upload.elements.file.files.length) {
    upload.elements.slug.value = upload.elements.file.files[0].name.replace(/\.gguf$/i, "").toLowerCase()
      .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 56);
  }
});
upload.addEventListener("submit", async event => {
  event.preventDefault();
  if (sending || !upload.elements.file.files.length) return;
  sending = true;
  paint();
  try {
    const sha = upload.elements.sha.value;
    await api("/manage/upload/" + encodeURIComponent(upload.elements.slug.value),
      { method: "PUT", body: upload.elements.file.files[0], headers: sha ? { "X-GGUF-SHA256": sha } : {} });
    upload.reset();
  } catch (error) {
    assign("message", error.message);
  } finally {
    sending = false;
    await refresh();
  }
});
locale();
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 1800);
