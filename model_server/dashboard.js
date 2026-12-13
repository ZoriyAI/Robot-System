"use strict";

const by = id => document.getElementById(id);
const source = new Map([...document.querySelectorAll("[data-ru]")].map(node => [node, node.textContent]));
const labels = new Map([...document.querySelectorAll("[data-ru-label]")].map(node => [node, node.getAttribute("aria-label")]));
let russian = navigator.language.toLowerCase().startsWith("ru");
let snapshot = null, cardSignature = "", secret = "", apiKey = "", connectedId = "";
let sending = false, measuring = false, sequence = 0;
let importSource = "catalog", importOptions = [], inspection = 0, inspecting = false;
let importError = null, selectedVariant = "", catalogSignature = "", inspectedLink = "";
let measurements = [], historyUnavailable = false, measuredProfile = null;
let planChoices = "", plan = null, planError = null, planGeneration = 0, planning = false;
let trafficReport = null, trafficSignature = "", trafficLoading = false, trafficUnavailable = false;
const t = (en, ru) => russian ? ru : en;
const show = (node, value) => { if (node.textContent !== value) node.textContent = value; };
const gib = n => Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 1 }).format(n / 2**30)
  + t(" GiB", " ГиБ");
const assign = (id, message) => show(by(id), message);
const capacitySize = n => n < 2**30
  ? Intl.NumberFormat(t("en", "ru"), { maximumFractionDigits: 1 }).format(n / 2**20) + t(" MiB", " МиБ")
  : gib(n);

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
  if (!response.ok) throw Object.assign(new Error(data.error?.message || data.error || response.statusText), {
    code: data.code, promptTokens: data.prompt_tokens, contextTokens: data.context_tokens,
  });
  return data;
}

function locale() {
  document.documentElement.lang = russian ? "ru" : "en";
  assign("language", t("RU", "EN"));
  by("language").setAttribute("aria-label", t("Русский", "English"));
  for (const [node, original] of source) show(node, russian ? node.dataset.ru : original);
  for (const [node, original] of labels) node.setAttribute("aria-label", russian ? node.dataset.ruLabel : original);
  by("tuning-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    t("MODEL-SERVER.md#tune-inference", "MODEL-SERVER.ru.md#настройка-скорости");
  by("network-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
    t("MODEL-SERVER.md#when-the-vm-needs-internet", "MODEL-SERVER.ru.md#когда-виртуалке-нужен-интернет");
  paintVariants();
  paintMeasurements();
  paintTraffic();
  paint();
}

async function refresh() {
  if (!secret) return;
  const revision = ++sequence;
  try {
    const next = await api("/manage/status");
    if (revision !== sequence) return;
    const opening = !snapshot;
    if (opening) {
      by("threads").value = next.active?.threads ?? next.threads;
      by("prompt-threads").value = next.active?.prompt_threads ?? next.threads;
      if (next.active) by("context").value = next.active.context;
      by("decoding").value = next.active?.decoding ?? "standard";
      by("kv-cache").value = next.active?.kv_cache ?? "f16";
      by("repack").value = next.active?.repack_preference ?? "auto";
    }
    const activeChanged = snapshot?.active?.id !== next.active?.id ||
      snapshot?.active?.context !== next.active?.context;
    const previousJob = snapshot?.job;
    const stoppedTransfer = next.job?.state === "error" && next.job.model === selectedVariant &&
      ["download", "import"].includes(next.job.kind) &&
      (previousJob?.state !== "error" || previousJob.model !== next.job.model || previousJob.done !== next.job.done);
    snapshot = next;
    if (opening) void loadMeasurements();
    else if (activeChanged || previousJob?.state !== next.job?.state) paintMeasurements();
    by("workspace").hidden = false;
    by("gate").hidden = true;
    for (const id of ["threads", "prompt-threads"]) {
      by(id).max = next.threads;
      if (+by(id).value > next.threads) by(id).value = next.threads;
    }
    paint();
    if (stoppedTransfer) refreshInspection();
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
  size.textContent = capacitySize(item.bytes) + (item.architecture ? " · " + item.architecture : "");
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
  const catalogKey = JSON.stringify([russian, status.catalog]);
  if (catalogKey !== catalogSignature) {
    catalogSignature = catalogKey;
    const catalog = by("catalog");
    const selected = catalog.value;
    catalog.replaceChildren(new Option(t("Choose a model", "Выберите модель"), ""),
      ...status.catalog.map(item => new Option(item.name + " · " + capacitySize(item.bytes), item.id)));
    catalog.value = status.catalog.some(item => item.id === selected) ? selected : "";
  }
  const key = JSON.stringify([russian, status.models, status.active?.id, locked]);
  if (key === cardSignature) return;
  cardSignature = key;
  const library = status.models.map(item => {
    const active = item.id === status.active?.id;
    return entry(item, "activate", active ? t("Active", "Активна") : t("Activate", "Активировать"), locked || active,
      () => activeSettings(item.id));
  });
  if (!library.length) {
    const empty = document.createElement("li");
    empty.className = "muted";
    empty.textContent = t("Models appear here after you add them above.", "Добавленные модели появятся здесь.");
    library.push(empty);
  }
  by("library").replaceChildren(...library);
}

const settingIds = ["context", "threads", "prompt-threads", "repack", "decoding", "kv-cache"];

function activeSettings(id) {
  return { id, context: +by("context").value, threads: +by("threads").value,
    prompt_threads: +by("prompt-threads").value, repack: by("repack").value,
    decoding: by("decoding").value, kv_cache: by("kv-cache").value };
}

function applyPreset() {
  const preset = by("preset").value;
  if (preset === "custom" || !snapshot) return;
  const cpus = snapshot.threads;
  by("context").value = 8192;
  by("threads").value = cpus;
  by("prompt-threads").value = preset === "repeat" && cpus === 4 ? 3 : cpus;
  by("repack").value = preset === "repeat" ? "off" : "auto";
  by("decoding").value = preset === "repeat" ? "ngram" : "standard";
  by("kv-cache").value = preset === "ram" ? "q8_0" : "f16";
  resetMemoryPlan();
  refreshInspection();
}

function lowerContextHint(ram) {
  if (!Number.isInteger(ram.suggested_context)) return "";
  const tokens = new Intl.NumberFormat(t("en", "ru")).format(ram.suggested_context);
  return t(`Try a context of ${tokens} tokens, then check RAM again.`,
    `Попробуйте контекст ${tokens} токенов и повторите проверку RAM.`);
}

function memoryPlanner() {
  const select = by("memory-model");
  const key = JSON.stringify([russian, snapshot.models.map(({ id, name }) => [id, name])]);
  if (key !== planChoices) {
    const selected = select.value || snapshot.active?.id;
    planChoices = key;
    select.replaceChildren(new Option(t("Choose a model", "Выберите модель"), ""),
      ...snapshot.models.map(item => new Option(item.name, item.id)));
    select.value = snapshot.models.some(item => item.id === selected) ? selected : "";
  }
  by("plan-memory").disabled = planning || !select.value;
  let message = "";
  if (planning) message = t("Reading the model and guest memory…", "Читаем модель и проверяем память VM…");
  else if (planError === "context") message = t("Choose a whole number between 1,024 and 32,768 context tokens.",
    "Укажите целое число токенов контекста от 1 024 до 32 768.");
  else if (planError) message = t("The estimate is unavailable. Check the settings and try again.",
    "Расчёт недоступен. Проверьте настройки и попробуйте ещё раз.");
  else if (plan) {
    const limit = t("Budget at check", "Лимит на момент проверки") + " " + capacitySize(plan.budget);
    const total = t("Estimated", "Расчёт") + " " + capacitySize(plan.estimated);
    const cache = typeof plan.kv_bytes === "number"
      ? t("Context cache", "Кэш контекста") + " " + capacitySize(plan.kv_bytes)
      : t("General estimate", "Общий расчёт");
    const explanation = {
      ready: t("The estimate fits the current budget.", "Оценка укладывается в текущий лимит."),
      recheck: t("Available RAM is below the estimate at the moment.", "Сейчас доступной RAM меньше расчёта."),
      short: t("Lower the context or choose a smaller model.", "Уменьшите контекст или выберите модель меньшего размера."),
    }[plan.fit] || "";
    message = [[total, cache, limit].join(" · ") + ".", explanation, lowerContextHint(plan)].filter(Boolean).join(" ");
  }
  assign("memory-plan-status", message);
}

function resetMemoryPlan() {
  ++planGeneration;
  plan = planError = null;
  planning = false;
  if (snapshot) memoryPlanner();
}

async function checkMemoryPlan(event) {
  event.preventDefault();
  resetMemoryPlan();
  const settings = activeSettings(by("memory-model").value);
  const context = by("context");
  if (!Number.isInteger(settings.context) || settings.context < +context.min || settings.context > +context.max) {
    planError = "context";
    memoryPlanner();
    return;
  }
  const ticket = planGeneration;
  planning = true;
  memoryPlanner();
  try {
    const result = await api("/manage/import/inspect", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({source: "installed", id: settings.id, context: settings.context, kv_cache: settings.kv_cache})});
    if (ticket === planGeneration) plan = result.variants[0].ram;
  } catch (error) {
    if (ticket === planGeneration) planError = error;
  } finally {
    if (ticket === planGeneration) {
      planning = false;
      memoryPlanner();
    }
  }
}

function importMessage(error) {
  if (!error || !russian) return error?.message || "";
  return {
    hub_link: "Вставьте ссылку на публичную модель или GGUF на Hugging Face.",
    hub_public: "Модель недоступна публично. Если файл у вас уже есть, выберите его через «Файл».",
    hub_unavailable: "Hugging Face не отвечает. Проверьте интернет в VM и повторите проверку.",
    hub_metadata: "Не удалось получить точные размеры и контрольные суммы. Попробуйте ссылку на конкретный GGUF.",
    hub_no_gguf: "Ни у одной полной модели не нашлось точных размеров и контрольных сумм GGUF.",
    hub_destination: "Hugging Face перенаправил загрузку на неподдерживаемый адрес.",
    hub_transfer: "Hugging Face не отдал файл. Проверьте интернет в VM и повторите загрузку.",
    hub_changed: "Выбранный вариант изменился. Снова проверьте ссылку и выберите модель.",
    gguf_model: "Выберите GGUF языковой модели.",
    gguf_split_upload: "Для GGUF из нескольких частей вставьте ссылку Hugging Face.",
    gguf_parts: "Заголовки частей GGUF не совпали. Выберите полный комплект файлов.",
    gguf_digest: "Контрольная сумма не совпала. Проверьте исходный файл и повторите загрузку.",
    gguf_incomplete: "Передача прервалась. Повторите загрузку.",
    gguf_changed: "Сохранённая загрузка изменилась. Проверьте модель перед повтором.",
    gguf_length: "Сервер прислал больше данных, чем указано для этого GGUF.",
    hub_range: "Сервер вернул неожиданный диапазон или размер файла. Проверьте ссылку и повторите.",
    hub_resume_space: "Источник требует загрузить GGUF с начала. Для этого на диске VM нужно больше места.",
    file_size: "Выберите файл GGUF размером до 1 ТиБ.",
    already_stored: "Модель уже есть в библиотеке.",
    disk_space: "Места на диске VM мало. Освободите место или выберите меньшую модель.",
    memory_unavailable: "Сервер пока не может проверить лимит RAM. Повторите проверку.",
  }[error.code] || error.message;
}

function paintVariants() {
  const variants = by("model-variant");
  by("variant-field").hidden = importSource !== "hub" || importOptions.length < 2;
  variants.replaceChildren(...importOptions.map(item => {
    const label = item.file ? item.file.replace(/-0{4}1-of-\d{5}\.gguf$/i, ".gguf") : item.name;
    return new Option(label + " · " + capacitySize(item.bytes), item.id);
  }));
  variants.value = selectedVariant;
}

function resetInspection() {
  inspection++;
  importOptions = [];
  importError = null;
  inspecting = false;
  paintVariants();
  if (snapshot) paint();
}

async function inspectImport(values, keepSelection = false) {
  const previous = selectedVariant;
  if (!keepSelection) resetInspection();
  else importError = null;
  const ticket = ++inspection;
  inspecting = true;
  paint();
  try {
    const result = await api("/manage/import/inspect", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: importSource, context: +by("context").value,
        kv_cache: by("kv-cache").value, variant: previous || undefined, ...values }) });
    if (ticket !== inspection) return;
    importOptions = result.variants;
    selectedVariant = importOptions.some(item => item.id === previous) ? previous : importOptions[0].id;
    if (importSource === "hub") inspectedLink = values.url;
    paintVariants();
  } catch (error) {
    if (ticket === inspection) {
      importError = error;
      importOptions = [];
      paintVariants();
    }
  } finally {
    if (ticket === inspection) { inspecting = false; paint(); }
  }
}

function refreshInspection() {
  const context = by("context");
  if (!snapshot || +context.value < +context.min || +context.value > +context.max) {
    resetInspection();
    return;
  }
  if (importSource === "catalog" && by("catalog").value) {
    inspectImport({ id: by("catalog").value });
  } else if (importSource === "file" && upload.elements.file.files[0] && upload.elements.slug.checkValidity()) {
    const file = upload.elements.file.files[0];
    inspectImport({ name: file.name, bytes: file.size, id: upload.elements.slug.value });
  } else if (importSource === "hub" && inspectedLink && inspectedLink === linkForm.elements.url.value.trim()) {
    inspectImport({ url: inspectedLink });
  } else resetInspection();
}

function paintImport(locked) {
  const item = importOptions.find(option => option.id === selectedVariant);
  by("capacity-empty").hidden = !!item;
  by("capacity-result").hidden = !item;
  by("hub-link").querySelector("button").disabled = inspecting;
  const job = snapshot.job;
  const failed = item && job?.model === item.id && job.state === "error" && ["import", "download", "upload"].includes(job.kind);
  const error = importError || (failed ? { message: job.message, code: job.code } : null);
  assign("import-notice", inspecting ? t("Checking the selected source…", "Проверяем выбранный источник…") : importMessage(error));
  by("import-notice").classList.toggle("warn", !!error);
  if (!item) return;
  const { disk, ram } = item;
  const stored = snapshot.models.some(model => model.id === item.id);
  const diskAvailable = locked ? disk.available : snapshot.disk_available ?? disk.available;
  const diskFits = disk.required <= diskAvailable;
  const name = item.name;
  assign("import-name", name);
  assign("import-file-size", capacitySize(item.bytes) + " · " + item.parts +
    t(item.parts === 1 ? " GGUF file" : " GGUF files", " · GGUF"));
  const hasPartial = Boolean(item.resume_bytes) && !stored;
  by("import-resume-size").hidden = !hasPartial;
  if (hasPartial) assign("import-resume-size", t("Already on disk: ", "Уже на диске: ") + capacitySize(item.resume_bytes));
  assign("import-add", hasPartial ? t("Continue download", "Продолжить загрузку") : t("Add to library", "Добавить в библиотеку"));
  assign("import-disk-text", capacitySize(disk.required) + t(" needed / ", " нужно / ") + capacitySize(diskAvailable) + t(" free", " свободно"));
  assign("import-ram-text", capacitySize(ram.estimated) + t(" estimated / ", " оценка / ") + capacitySize(ram.budget) + t(" budget now", " лимит сейчас"));
  const cacheType = ram.cache_type === "q8_0" ? "Q8" : "F16";
  assign("import-ram-basis", Number.isFinite(ram.kv_bytes)
    ? t("Estimated context cache ", "Оценка кэша контекста ") + capacitySize(ram.kv_bytes) + " · " + cacheType
    : t("The estimate includes a general context allowance.", "В расчёте используется общий запас под контекст."));
  for (const [id, required, available, fit] of [["import-disk", disk.required, diskAvailable, diskFits],
    ["import-ram", ram.estimated, ram.budget, ram.fit === "ready"]]) {
    const meter = by(id);
    meter.value = Math.min(1, required / Math.max(1, available));
    meter.dataset.fit = fit ? "ready" : "short";
    meter.setAttribute("aria-valuetext", by(id + "-text").textContent);
  }
  const context = new Intl.NumberFormat(t("en", "ru")).format(ram.context);
  const fit = {
    ready: t("RAM looks sufficient at ", "Предварительно RAM хватает при контексте ") + context + t(" context tokens. The server checks again on start.", " токенов. Сервер проверит память ещё раз при запуске."),
    recheck: t("RAM is tight at ", "Сейчас мало RAM при контексте ") + context +
      (snapshot.active ? t(" context tokens. Stop the active model or lower the context before starting.",
        " токенов. Остановите активную модель или уменьшите контекст перед запуском.")
        : t(" context tokens. Free RAM or lower the context before starting.",
          " токенов. Освободите RAM или уменьшите контекст перед запуском.")),
    short: t("This needs more RAM at ", "Модель требует больше RAM при контексте ") + context + t(" context tokens. Choose a smaller model or lower the context.", " токенов. Выберите меньшую модель или уменьшите контекст."),
  }[ram.fit];
  by("import-disk-fit").hidden = stored || diskFits;
  assign("import-disk-fit", t("Free space on the VM disk or choose a smaller model to add.", "Освободите место на диске VM или выберите модель меньшего размера."));
  const suggestion = inspecting ? "" : lowerContextHint(ram);
  assign("import-fit", stored ? t("Added to the library. Open it to start the model.", "Модель в библиотеке. Откройте её для запуска.")
    : [fit, suggestion].filter(Boolean).join(" "));
  by("import-fit").classList.toggle("warn", !stored && ram.fit !== "ready");
  by("import-details").hidden = !item.repo;
  assign("import-provenance", item.repo ? item.repo + " · " + item.revision : "");
  by("import-add").hidden = stored;
  by("import-add").disabled = locked || inspecting || !diskFits;
  by("import-library").hidden = !stored;
}

function measurementLabel(workload) {
  return {
    registry: t("Registry lookup", "Поиск по реестру"),
    "registry-followup": t("Registry follow-up", "Повторный запрос к реестру"),
    "camera-tools": t("Camera tool calls", "Вызовы инструментов камеры"),
    "repeated-json": t("Repeated JSON", "Повторяющийся JSON"),
  }[workload];
}

function measurementSettings(settings, format) {
  const profile = settings.decoding === "ngram" ? "N-gram" : t("Standard", "Обычная");
  const repack = settings.repack ? t("repack on", "с переупаковкой") : t("repack off", "без переупаковки");
  return [profile, settings.kv_cache === "q8_0" ? "Q8" : "F16", repack,
    t("context ", "контекст ") + format(settings.context),
    t("gen ", "генерация ") + format(settings.threads) + t(" / prompt ", " / промпт ") +
    format(settings.prompt_threads ?? settings.threads) + t(" threads", " пот.")].join(" · ");
}

function median(values) {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  if (!sorted.length) return null;
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

function sameMeasurementScope(first, second) {
  return !!first && !!second && first.build === second.build && first.vcpus === second.vcpus &&
    first.fixture_version === second.fixture_version;
}

function profileWithValidSettings(settings, threads) {
  return [settings.threads, settings.prompt_threads].every(value => Number.isInteger(value) && value >= 1 && value <= threads) &&
    ["off", "auto"].includes(settings.repack_preference) && ["standard", "ngram"].includes(settings.decoding) &&
    ["f16", "q8_0"].includes(settings.kv_cache);
}

function paintComparison(format) {
  const active = snapshot?.active;
  const selected = by("workload").value;
  const basis = snapshot?.profile_comparison;
  const groups = new Map();
  for (const row of measurements) {
    const settings = row.settings;
    if (!active || row.workload !== selected || settings.id !== active.id || settings.context !== active.context) continue;
    const key = JSON.stringify([settings.threads, settings.prompt_threads, settings.repack,
      settings.repack_preference, settings.decoding, settings.kv_cache]);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  }
  const ranked = [];
  const rows = [...groups.values()].map(samples => {
    const {settings} = samples[0];
    const comparable = samples.filter(sample => sameMeasurementScope(sample.profile_comparison, basis));
    if (profileWithValidSettings(settings, snapshot.threads) && comparable.length >= 3 &&
        comparable.every(sample => sample.exact && Number.isFinite(sample.wall_ms) && sample.wall_ms > 0)) {
      ranked.push({settings, count: comparable.length, time: median(comparable.map(sample => sample.wall_ms))});
    }
    const item = document.createElement("li");
    const profile = document.createElement("strong");
    profile.textContent = measurementSettings(settings, format);
    if (settings.repack_preference === "auto") profile.textContent += " · " + t("Auto", "Авто");
    const metrics = document.createElement("span");
    const correct = samples.filter(sample => sample.exact).length;
    const middleMs = median(samples.map(sample => sample.wall_ms));
    metrics.className = correct === samples.length ? "teal-accent" : "warm-accent";
    metrics.textContent = t("Matched ", "Совпало ") + correct + "/" + samples.length +
      " · " + t("Median time ", "Медиана ") + format(middleMs === null ? null : middleMs / 1000) + t(" s", " с");
    item.append(profile, metrics);
    return item;
  });
  ranked.sort((first, second) => first.time - second.time);
  measuredProfile = ranked.length >= 2 && ranked[0].time < ranked[1].time ? ranked[0].settings : null;
  by("measured-profile").hidden = !measuredProfile;
  if (measuredProfile) {
    assign("measured-profile-summary", measurementSettings(measuredProfile, format) + " · " +
      format(ranked[0].time / 1000) + t(" s median · matched ", " с медиана · совпало ") +
      ranked[0].count + "/" + ranked[0].count);
  }
  by("benchmark-comparison").hidden = rows.length < 2;
  if (rows.length < 2) return;
  assign("comparison-scope", measurementLabel(selected) + " · " + active.id);
  by("comparison-rows").replaceChildren(...rows);
}

function loadMeasuredProfile() {
  const settings = measuredProfile;
  if (!settings || snapshot?.active?.id !== settings.id || snapshot.active.context !== settings.context ||
      !profileWithValidSettings(settings, snapshot.threads)) return;
  const fields = {
    context: settings.context, threads: settings.threads, "prompt-threads": settings.prompt_threads,
    decoding: settings.decoding, repack: settings.repack_preference, "kv-cache": settings.kv_cache,
  };
  for (const [id, value] of Object.entries(fields)) by(id).value = value;
  by("preset").value = "custom";
  resetMemoryPlan();
  by("profile-prepared").hidden = false;
  by("apply-settings").focus();
  by("apply-settings").scrollIntoView({block: "center", behavior: "instant"});
}

async function loadMeasurements() {
  try {
    const report = await api("/manage/measurements");
    const byId = new Map(report.records.map(record => [record.id, record]));
    const tabOnly = measurements.filter(record => !record.id || !byId.has(record.id));
    measurements = [...tabOnly, ...byId.values()].slice(0, report.capacity);
    historyUnavailable = false;
  } catch {
    historyUnavailable = true;
  }
  paintMeasurements();
}

async function exportMeasurements() {
  try {
    const report = await api("/manage/measurements");
    downloadJson("robot-system-model-measurements.json", report);
  } catch {
    historyUnavailable = true;
    paintMeasurements();
  }
}

function downloadJson(filename, report) {
  const link = document.createElement("a");
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2) + "\n"], { type: "application/json" }));
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function loadTraffic() {
  if (!secret || !by("request-traffic").open || trafficLoading) return;
  trafficLoading = true;
  try {
    trafficReport = await api("/manage/traffic");
    trafficUnavailable = false;
  } catch {
    trafficUnavailable = true;
  } finally {
    trafficLoading = false;
    paintTraffic();
  }
}

function paintTraffic() {
  const records = trafficReport?.records || [];
  const language = t("en", "ru");
  const fmt = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const count = records.length;
  assign("traffic-count", count ? fmt.format(count) : "");
  by("export-traffic").disabled = !count;
  assign("traffic-status", trafficUnavailable
    ? t("Recent requests are unavailable.", "Сводка запросов пока недоступна.")
    : count ? "" : t("Send a request from OpenCode or another client.", "Отправьте запрос из OpenCode или другого клиента."));
  const signature = JSON.stringify([language, records.slice(0, 12)]);
  if (signature === trafficSignature) return;
  trafficSignature = signature;
  const seconds = value => Number.isFinite(value) ? fmt.format(value / 1000) + t(" s", " с") : "—";
  const rate = value => Number.isFinite(value) ? fmt.format(value) + t(" tokens/s", " ток./с") : "—";
  const verdict = {
    completed: t("Completed", "Завершён"), interrupted: t("Interrupted", "Прерван"), engine_error: t("Engine error", "Ошибка движка"),
    context_length_exceeded: t("Context too small", "Запрос не помещается в контекст"),
    switching: t("Switch in progress", "Идёт смена модели"), queue_full: t("Waiting place occupied", "Место в очереди занято"),
    wait_timeout: t("Wait limit reached", "Истекло время ожидания"),
  };
  by("traffic-rows").replaceChildren(...records.slice(0, 12).map(row => {
    const li = document.createElement("li");
    const title = document.createElement("strong");
    const numbers = document.createElement("span");
    const metrics = document.createElement("span");
    const outcome = row.output_limit_before_reply
      ? t("Token limit before reply", "Лимит токенов исчерпан до ответа")
      : verdict[row.outcome];
    title.textContent = [row.model, new Date(row.recorded_at).toLocaleTimeString(language), outcome].filter(Boolean).join(" · ");
    numbers.textContent = [t("Wait ", "Ожидание ") + seconds(row.queue_ms), t("First text ", "До первого текста ") + seconds(row.first_text_ms),
      t("Total ", "Всего ") + seconds(row.wall_ms), t("Generation ", "Генерация ") + rate(row.decode_tokens_per_second)].join(" · ");
    metrics.className = "muted";
    const token = value => Number.isInteger(value) ? fmt.format(value) : "—";
    metrics.textContent = t("Input and output tokens ", "Токены ввода и вывода ") +
      token(row.input_tokens) + " → " + token(row.output_tokens);
    li.append(title, numbers, metrics);
    if (row.outcome === "context_length_exceeded") {
      const hint = document.createElement("span");
      hint.textContent = t("Request / engine context: ", "Запрос / контекст движка: ") +
        token(row.input_tokens) + " / " + token(row.context) + t(" tokens. ", " токенов. ") +
        t("Start a new OpenCode session, send fewer files or tool results, or check RAM before raising the context.",
          "Начните новую сессию OpenCode, передайте меньше файлов или результатов инструментов либо проверьте RAM перед увеличением контекста.");
      li.append(hint);
    }
    if (row.output_limit_before_reply) {
      const hint = document.createElement("span");
      hint.textContent = t(
        "Reasoning used the available tokens. Increase the output limit in your client if the context allows it.",
        "Токены ушли на рассуждение. Увеличьте лимит ответа в клиенте, если позволяет контекст.");
      li.append(hint);
    }
    return li;
  }));
}

function paintMeasurements() {
  const fmt = new Intl.NumberFormat(t("en", "ru"), { maximumFractionDigits: 2 });
  const number = value => Number.isFinite(value) ? fmt.format(value) : "—";
  const rows = measurements.map(result => {
    const li = document.createElement("li");
    const subject = document.createElement("strong");
    const model = snapshot?.models.find(item => item.id === result.settings.id);
    subject.textContent = (model?.name || result.settings.id) + " · " + measurementLabel(result.workload);
    const settings = document.createElement("span");
    settings.textContent = measurementSettings(result.settings, number);
    const rates = document.createElement("span");
    const units = t(" tok/s", " ток./с");
    rates.textContent = [t("Prompt ", "Промпт ") + number(result.prompt_per_second) + units,
      t("Decode ", "Генерация ") + number(result.predicted_per_second) + units,
      number(Number.isFinite(result.wall_ms) ? result.wall_ms / 1000 : null) + t(" s total", " с всего"),
      number(result.input_tokens) + " → " + number(result.output_tokens) + t(" tokens", " ток.")].join(" · ");
    const quality = document.createElement("span");
    quality.className = result.exact ? "teal-accent" : "warm-accent";
    if (result.checks) {
      const checked = passed => passed === null ? t("skipped", "пропущено")
        : passed ? t("matched", "верно") : t("mismatch", "ошибка");
      quality.textContent = [t("Read ", "Чтение ") + checked(result.checks.read),
        t("Update ", "Обновление ") + checked(result.checks.update)].join(" · ");
    } else {
      quality.textContent = result.exact ? t("Matched the expected answer", "Совпало с эталоном")
        : t("Answer differed from the reference", "Ответ отличается от эталона");
    }
    li.append(subject, settings, rates, quality);
    if (result.workload === "registry-followup") {
      const timing = document.createElement("span");
      const seconds = value => Number.isFinite(value) ? number(value / 1000) + t(" s", " с") : "—";
      timing.textContent = t("Time to visible text ", "Время до первого текста ") +
        seconds(result.cold_first_visible_ms) + " → " + seconds(result.first_visible_ms) +
        " · " + t("Total ", "Всего ") + seconds(result.cold_wall_ms) + " → " + seconds(result.wall_ms) +
        " · " + t("Reused prompt tokens ", "Повторно использовано токенов ") + number(result.cached_prompt_tokens);
      li.append(timing);
    }
    if (result.recorded_at) {
      const date = document.createElement("time");
      date.dateTime = result.recorded_at;
      date.textContent = new Date(result.recorded_at).toLocaleString(t("en", "ru"));
      li.append(date);
    }
    return li;
  });
  by("measurements").replaceChildren(...rows);
  by("measurement-history").hidden = !rows.length;
  assign("measurement-count", String(rows.length));
  by("export-measurements").disabled = historyUnavailable || !measurements.some(result => result.id);
  const historyText = t("Saved measurements are unavailable. New results still appear in this tab.",
    "Сохранённые замеры недоступны. Новые результаты по-прежнему появляются в этой вкладке.");
  assign("history-status", historyUnavailable ? historyText : "");
  by("history-status").hidden = !historyUnavailable;
  paintComparison(number);
}

function jobText(job) {
  if (!job) return "";
  if (job.code === "activation_restored") return t("Switch failed. The previous model is active again.", "Модель не переключилась. Прежняя снова работает.");
  if (job.code === "activation_restore_failed") return t("Switch and recovery failed. Open the engine log for details.", "Смена модели и восстановление не удались. Подробности в журнале движка.");
  if (job.state === "error") return importMessage(job);
  if (job.state === "done" && ["import", "download", "upload"].includes(job.kind)) {
    return t("Model added to the library.", "Модель добавлена в библиотеку.");
  }
  if (job.reused) return t("These settings are already active. The model kept running.", "Эти настройки уже действуют. Модель продолжает работать.");
  if (job.state === "done") return t("Operation completed.", "Операция завершена.");
  if (job.recovering) return t("Restoring the previously active model…", "Восстанавливаем прежнюю модель…");
  return {
    queued: t("Starting…", "Запускаем…"),
    inspect: t("Checking the pinned model revision…", "Проверяем закреплённую ревизию модели…"),
    transfer: t("Transferring and hashing GGUF files…", "Переносим и проверяем файлы GGUF…"),
    verify: t("Checking GGUF format…", "Проверяем формат GGUF…"),
    drain: t("Waiting for the active request…", "Ожидаем завершения текущего запроса…"),
    stop: t("Stopping the previous engine…", "Останавливаем прежний движок…"),
    memory: t("Checking available RAM…", "Проверяем свободную RAM…"),
    load: t("Loading weights into the CPU engine…", "Загружаем веса в CPU‑движок…"),
    warm: t("Checking a streaming answer…", "Проверяем потоковый ответ…"),
  }[job.phase] || "";
}

function paintFirstRun() {
  const { active, job, models } = snapshot;
  let target, label, description;
  if (job?.state === "running" || sending) {
    target = "runtime-heading";
    label = t("See operation", "Перейти к статусу");
    description = t("Model Server is working. Follow its progress in the runtime panel.",
      "Model Server выполняет операцию. Ход работы показан в панели активной модели.");
  } else if (active && apiKey && connectedId === active.id) {
    target = "traffic-heading";
    label = t("Inspect client requests", "Посмотреть запросы клиентов");
    description = t("Keep the tunnel open and send a short question from OpenCode. Look for its result below.",
      "Оставьте туннель открытым и задайте в OpenCode короткий вопрос. Результат запроса появится в списке.");
  } else if (active) {
    target = "connect-heading";
    label = t("Set up OpenCode", "Подключить OpenCode");
    description = t("A model is running. Choose your OpenCode version and prepare the configuration.",
      "Модель запущена. Выберите свою версию OpenCode и подготовьте настройки.");
  } else if (models.length) {
    target = "library-heading";
    label = t("Open model library", "Открыть библиотеку моделей");
    description = t("Activate a model from your library before connecting OpenCode.",
      "Активируйте модель из библиотеки, чтобы подключить OpenCode.");
  } else {
    target = "import-heading";
    label = t("Choose a model source", "Выбрать источник модели");
    description = t("Start with a small catalog model, a public Hugging Face link, or a GGUF file.",
      "Выберите небольшую модель из каталога, открытую ссылку Hugging Face или файл GGUF.");
  }
  assign("first-run-description", description);
  assign("first-run-action", label);
  by("first-run-action").href = "#" + target;
}

function paint() {
  if (!snapshot) return;
  memoryPlanner();
  const { active, job, memory, threads } = snapshot;
  const locked = sending || measuring || job?.state === "running";
  assign("resources", [gib(memory.MemTotal), threads + " vCPU", gib(memory.MemAvailable) + t(" available", " доступно")].join(" · "));
  assign("active", active ? active.name : t("No model running", "Модель остановлена"));
  const usage = snapshot.engine_memory;
  const displayMemory = bytes => typeof bytes === "number" ? capacitySize(bytes) : t("Unavailable", "Недоступно");
  by("engine-memory").hidden = !active;
  assign("memory-estimate", displayMemory(usage?.estimate_bytes));
  assign("memory-current", displayMemory(usage?.current_bytes));
  assign("memory-peak", displayMemory(usage?.peak_bytes));
  const displayedLimit = usage?.limit_unbounded ? t("Unlimited", "Без лимита") : displayMemory(usage?.limit_bytes);
  assign("memory-limit", displayedLimit);
  const showLimit = usage?.limit_unbounded || typeof usage?.limit_bytes === "number";
  assign("memory-glance", typeof usage?.current_bytes === "number"
    ? displayMemory(usage.current_bytes) + (showLimit ? " / " + displayedLimit : "")
    : t("Readings unavailable", "Показания недоступны"));
  assign("memory-swap", displayMemory(usage?.swap_bytes));
  assign("operation", jobText(job));
  by("operation").classList.toggle("warn", job?.state === "error");
  const progress = by("progress");
  progress.hidden = !locked || !job?.total;
  progress.max = job?.total || 1;
  progress.value = job?.done || 0;
  by("stop").disabled = locked || !active;
  by("connect").disabled = locked || !active;
  const outputChoice = by("client-output-limit");
  outputChoice.disabled = locked || !active;
  if (active) {
    const cap = Math.floor(active.context / 2);
    for (const option of outputChoice.options) {
      option.disabled = option.value !== "max" && Number(option.value) > cap;
    }
    if (Number(outputChoice.value) > cap) outputChoice.value = "max";
    const tokens = new Intl.NumberFormat(t("en", "ru")).format(cap);
    assign("client-output-max", t("Maximum", "Максимум") + " · " + tokens);
  }
  by("apply-settings").disabled = locked || !active;
  by("measure").disabled = locked || !active;
  by("workload").disabled = locked;
  if (!snapshot.switching && connectedId !== active?.id) {
    apiKey = "";
    by("connection").hidden = true;
  }
  by("copy-config").disabled = by("copy-key").disabled = locked || !active;
  if (!locked) connection();
  cards(snapshot, locked);
  paintImport(locked);
  paintFirstRun();
}

async function measure() {
  if (measuring || !snapshot?.active) return;
  measuring = true;
  assign("measure-status", by("workload").value === "registry-followup"
    ? t("Measuring a first query and a follow-up…", "Измеряем новый запрос и повторное обращение к реестру…")
    : t("Running the selected test…", "Выполняем выбранный тест…"));
  paint();
  try {
    const result = await api("/manage/measure", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ workload: by("workload").value }) });
    measurements.unshift(result);
    if (measurements.length > 24) measurements.pop();
    if (result.saved) historyUnavailable = false;
    paintMeasurements();
    by("measurement-history").open = true;
    assign("measure-status", result.saved === false
      ? t("Measurement finished. Saving it could not be confirmed.", "Замер завершён. Сохранение подтвердить не удалось.")
      : "");
  } catch (error) {
    if (error.code === "measurement_context") {
      const counts = number(error.promptTokens) + " / " + number(error.contextTokens);
      assign("measure-status", t("Prompt tokens / model context: ", "Токенов в запросе / контекст модели: ") + counts +
        t(". Choose a model with a longer context to run this test.", ". Для этого теста выберите модель с большим контекстом."));
    } else {
      assign("measure-status", error.message);
    }
  } finally {
    measuring = false;
    paint();
  }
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
    assign("message", importMessage(error));
  } finally {
    sending = false;
    paint();
  }
}

function connection() {
  const active = snapshot?.active;
  if (!active || !apiKey || active.id !== connectedId) return;
  const baseURL = location.origin + "/v1";
  const cap = Math.floor(active.context / 2);
  const selected = by("client-output-limit").value;
  const output = selected === "max" ? cap : Math.min(cap, Number(selected || 1024));
  const models = { [active.id]: { name: active.name, limit: { context: active.context, output } } };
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
by("preset").addEventListener("change", () => {
  by("profile-prepared").hidden = true;
  applyPreset();
});
for (const id of settingIds) by(id).addEventListener("input", () => {
  by("preset").value = "custom";
  by("profile-prepared").hidden = true;
});
for (const id of ["context", "kv-cache", "memory-model"]) by(id).addEventListener("input", resetMemoryPlan);
by("kv-cache").addEventListener("change", refreshInspection);
by("memory-planner").addEventListener("submit", checkMemoryPlan);
by("apply-settings").addEventListener("click", () => {
  by("profile-prepared").hidden = true;
  submit("activate", activeSettings(snapshot.active.id));
});
by("measure").addEventListener("click", measure);
by("version").addEventListener("change", connection);
by("client-output-limit").addEventListener("change", connection);
by("connect").addEventListener("click", async () => {
  try {
    const result = await api("/manage/connect");
    connectedId = result.active.id;
    apiKey = result.key;
    paint();
  } catch (error) {
    assign("message", error.message);
  }
});
by("copy-config").addEventListener("click", () => copy(by("config").textContent));
by("copy-key").addEventListener("click", () => copy(apiKey));
const upload = by("upload");
const linkForm = by("hub-link");
by("import-sources").addEventListener("change", event => {
  if (event.target.name !== "model-source") return;
  importSource = event.target.value;
  for (const sourceName of ["catalog", "hub", "file"]) by("source-" + sourceName).hidden = sourceName !== importSource;
  refreshInspection();
});
by("catalog").addEventListener("change", refreshInspection);
by("context").addEventListener("change", refreshInspection);
linkForm.elements.url.addEventListener("input", () => { inspectedLink = ""; resetInspection(); });
linkForm.addEventListener("submit", event => {
  event.preventDefault();
  inspectImport({ url: linkForm.elements.url.value.trim() });
});
by("model-variant").addEventListener("change", event => {
  selectedVariant = event.target.value;
  inspectImport({ url: inspectedLink }, true);
});
upload.elements.file.addEventListener("change", () => {
  const file = upload.elements.file.files[0];
  upload.elements.slug.value = file?.name.replace(/\.gguf$/i, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 56) || "model";
  upload.elements.sha.value = "";
  refreshInspection();
});
upload.elements.slug.addEventListener("change", refreshInspection);
upload.addEventListener("submit", event => {
  event.preventDefault();
  by("import-add").click();
});
by("import-library").addEventListener("click", () => by("library-heading").focus({ preventScroll: true }));
by("import-add").addEventListener("click", async () => {
  const item = importOptions.find(option => option.id === selectedVariant);
  if (!item || sending) return;
  importError = null;
  if (importSource === "catalog") return submit("download", { id: item.id });
  if (importSource === "hub") return submit("import/hub", { id: item.id, url: item.url });
  if (!upload.checkValidity()) {
    upload.querySelector("details").open = true;
    upload.reportValidity();
    return;
  }
  sending = true;
  paint();
  try {
    const file = upload.elements.file.files[0];
    const sha = upload.elements.sha.value;
    const headers = { "X-GGUF-Name": encodeURIComponent(file.name) };
    if (sha) headers["X-GGUF-SHA256"] = sha;
    await api("/manage/upload/" + encodeURIComponent(item.id), { method: "PUT", body: file, headers });
  } catch (error) {
    importError = error;
  } finally {
    sending = false;
    await refresh();
  }
});
by("workload").addEventListener("change", paintMeasurements);
by("load-measured-profile").addEventListener("click", loadMeasuredProfile);
by("export-measurements").addEventListener("click", exportMeasurements);
by("first-run-action").addEventListener("click", event => {
  const target = by(event.currentTarget.hash.slice(1));
  if (target.id === "traffic-heading") by("request-traffic").open = true;
  target.focus({ preventScroll: true });
});
by("request-traffic").addEventListener("toggle", loadTraffic);
by("export-traffic").addEventListener("click", () => {
  if (trafficReport?.records.length) downloadJson("robot-system-recent-requests.json", trafficReport);
});
locale();
refresh();
setInterval(() => { if (!document.hidden) { refresh(); loadTraffic(); } }, 1800);
