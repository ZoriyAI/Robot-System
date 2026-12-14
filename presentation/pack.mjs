import { readFile, writeFile } from "node:fs/promises";

const read = (file) => readFile(new URL(file, import.meta.url), "utf8");
const history = JSON.parse(await read("../docs/RELEASE-PERFORMANCE.json"));
const release = history.releases.at(-1)?.tag;
if (!/^v[0-9]+\.[0-9]+\.[0-9]+(?:-(?:preview|rc)\.[0-9]+)?$/.test(release)) {
  throw new Error("Expected the current published-release tag in the release index");
}
const [source, css, script] = await Promise.all(["index.html", "style.css", "motion-app.js"].map(read));
const template = source.replaceAll("__CURRENT_RELEASE__", release);
const notices = await Promise.all(["../LICENSE", "../licenses/Motion-MIT.md",
  "../licenses/Framer-Motion-MIT.md", "../licenses/Chart.js-MIT.md", "../licenses/Kurkle-Color-MIT.md"].map(read));
const icon = (await readFile(new URL("favicon.ico", import.meta.url))).toString("base64");
const assets = await Promise.all([
  ["src", "studio-workspace.png", "image/png"],
  ["src", "studio-skills.en.webp", "image/webp"],
  ["src", "studio-skills.ru.webp", "image/webp"],
  ["src", "training-resume-phone.en.png", "image/png"],
  ["src", "training-resume-phone.ru.png", "image/png"],
  ["src", "model-server-import.png", "image/png"],
  ["srcset", "model-server-import-phone.en.png", "image/png"],
  ["srcset", "model-server-import-phone.ru.png", "image/png"],
  ["src", "studio-showcase.webp", "image/webp"],
  ["src", "studio-showcase.en.webp", "image/webp"],
  ["src", "cluster-node32.ru.png", "image/png"],
  ["src", "cluster-node32.en.png", "image/png"],
  ["poster", "mcp-workflow-still.png", "image/png"],
  ["src", "mcp-workflow.mp4", "video/mp4"],
  ["poster", "studio-first-launch.webp", "image/webp"],
  ["src", "studio-first-launch.mp4", "video/mp4"],
  ["poster", "robot-x-console-recovery.png", "image/png"],
  ["src", "robot-x-console-recovery.mp4", "video/mp4"],
].map(async ([attribute, filename, type]) => {
  const asset = await readFile(new URL(`../docs/assets/${filename}`, import.meta.url));
  return [`${attribute}="../docs/assets/${filename}"`, `${attribute}="data:${type};base64,${asset.toString("base64")}"`];
}));
const english = JSON.parse(await read("english.json"));
const demonstrations = JSON.parse(await read("demonstrations.json"));
const nativeTraining = JSON.parse(await read("../docs/CPU-LORA-NATIVE-KVM-RESULTS.json"));
const mcpDoctor = JSON.parse(await read("../docs/MCP-DOCTOR-RESULTS.json"));
const problems = JSON.parse(await read("user-problems.json"));
const contextFit = JSON.parse(await read("../docs/MODEL-CONTEXT-FIT-RESULTS.json"));
const largeCpuModels = JSON.parse(await read("../docs/LARGE-CPU-MODEL-RESULTS.json"));
const largeCpuTuning = JSON.parse(await read("../docs/LARGE-CPU-MODEL-FOLLOWUP-RESULTS.json"));
const clusterPreview = JSON.parse(await read("../docs/CLUSTER-PREVIEW-RESULTS.json"));
const clusterNodeLive = JSON.parse(await read("../docs/CLUSTER-NODE32-RESULTS.json"));
const cloudClusterLive = JSON.parse(await read("../docs/CLUSTER-CLOUD-ASSISTANTS-RESULTS.json"));
const mainBotLive = JSON.parse(await read("../docs/MAIN-PANEL-BOT-NODE-RESULTS.json"));
const maintenance = JSON.parse(await read("../docs/CLUSTER-NODE-MAINTENANCE-RESULTS.json"));
const backgroundProof = JSON.parse(await read("../docs/CLUSTER-BACKGROUND-JOBS-RESULTS.json"));
const diagnosticsProof = JSON.parse(await read("../docs/CLUSTER-DIAGNOSTICS-RESULTS.json"));
const localPlacementProof = JSON.parse(await read("../docs/CLUSTER-LOCAL-PLACEMENT-RESULTS.json"));
const modelLab = JSON.parse(await read("../docs/MODEL-SERVER-RESULTS.json"));
const robotResponse = JSON.parse(await read("../docs/ROBOT-X-RESPONSE.json"));
const robotPaired = JSON.parse(await read("../docs/ROBOT-X-PAIRED-RESPONSE.json"));
const sft = JSON.parse(await read("../docs/SFT-RESULTS.json"));
const sftProjection = JSON.parse(await read("../docs/SFT-PROJECTION-RESULTS.json"));
const sftCorpusMemory = JSON.parse(await read("../docs/SFT-CORPUS-MEMORY-RESULTS.json"));
const indexedTraining = JSON.parse(await read("../docs/SFT-INDEXED-TRAINING-RESULTS.json"));
const sftBatch = JSON.parse(await read("../docs/SFT-BATCHED-EVAL-RESULTS.json"));
const trainingLive = JSON.parse(await read("../docs/STUDIO-TRAINING-LIVE-RESULTS.json"));
const activation = JSON.parse(await read("../docs/MODEL-ACTIVATION-RESULTS.json"));
const training = JSON.parse(await read("../docs/CPU-TRAINING-RESULTS.json"));
const studioTraining = JSON.parse(await read("../docs/TRAINING-STUDIO-PACKAGER-RESULTS.json"));
const cpuPresets = JSON.parse(await read("../docs/MODEL-CPU-PRESET-RESULTS.json"));
const modelMemory = JSON.parse(await read("../docs/MODEL-MEMORY-RESULTS.json"));
const warmPrefix = JSON.parse(await read("../docs/MODEL-WARM-PREFIX-RESULTS.json"));
const repackLab = JSON.parse(await read("../docs/MODEL-CPU-REPACK-RESULTS.json"));
const kvLab = JSON.parse(await read("../docs/MODEL-KV-CACHE-RESULTS.json"));
const trafficLab = JSON.parse(await read("../docs/MODEL-TRAFFIC-RESULTS.json"));
const cpuToolLab = JSON.parse(await read("../docs/OPENCODE-CPU-TOOL-TASK-RESULTS.json"));
const resumeLab = JSON.parse(await read("../docs/MODEL-DOWNLOAD-RESUME-RESULTS.json"));
const measuredProfile = JSON.parse(await read("../docs/MODEL-PROFILE-COMPARISON-RESULTS.json"));
const memoryModes = JSON.parse(await read("../docs/MODEL-CPU-MEMORY-MODES.json"));
const localizedCapture = async stem => Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const blob = await readFile(new URL(`../docs/assets/${stem}.${language}.png`, import.meta.url));
  return [language, blob.toString("base64")];
})));
const [modelMemoryImages, modelComparisonImages, studioTrainingImages, warmPrefixImages, ramPlannerImages] = await Promise.all(
  ["model-memory", "model-compare", "studio-training-package", "model-warm-followup", "model-ram-planner"].map(localizedCapture));
const contextFitImages = await localizedCapture("model-context-fit");
const clusterNodeImages = await localizedCapture("cluster-node32");
const mainBotImages = await localizedCapture("main-bot-node");
const studioMainImages = await localizedCapture("studio-open-main");
const studioMCPNodeImages = await localizedCapture("studio-mcp-node");
const studioServiceNodeImages = await localizedCapture("studio-service-node");
const agentActivityImages = await localizedCapture("studio-agent-activity");
const agentWorker = JSON.parse(await read("../docs/AGENT-WORKER-RESULTS.json"));
const studioAgentScheduleImages = await localizedCapture("studio-agent-schedule");
const agentSchedule = JSON.parse(await read("../docs/AGENT-SCHEDULE-RESULTS.json"));
const teamMCP = JSON.parse(await read("../docs/TEAM-MCP-RESULTS.json"));
const teamPlanImages = await localizedCapture("studio-team-plan");
const teamPlan = JSON.parse(await read("../docs/TEAM-PLAN-RESULTS.json"));
const teamMemoryImages = await localizedCapture("studio-team-memory");
const teamMemory = JSON.parse(await read("../docs/TEAM-MEMORY-RESULTS.json"));
const agentNodeImages = await localizedCapture("studio-agent-node");
const agentNode = JSON.parse(await read("../docs/AGENT-NODE-RESULTS.json"));
const teamProductivity = JSON.parse(await read("../docs/TEAM-PRODUCTIVITY-RESULTS.json"));
const teamStatusImages = await localizedCapture("studio-team-status");
const teamStatus = JSON.parse(await read("../docs/TEAM-STATUS-RESULTS.json"));
const githubEvidenceImages = await localizedCapture("studio-github-evidence");
const githubEvidence = JSON.parse(await read("../docs/GITHUB-EVIDENCE-RESULTS.json"));
const agentCapacityImages = await localizedCapture("studio-agent-capacity");
const agentCapacity = JSON.parse(await read("../docs/MODEL-ADMISSION-RESULTS.json"));
const sharedAttemptImages = await localizedCapture("studio-shared-attempt");
const sharedAttempt = JSON.parse(await read("../docs/TEAM-ATTEMPTS-RESULTS.json"));
const attemptMetricsImages = await localizedCapture("studio-attempt-metrics");
const attemptMetrics = JSON.parse(await read("../docs/TEAM-METRICS-RESULTS.json"));
const leaseRecoveryImages = await localizedCapture("studio-lease-recovery");
const leaseRecovery = JSON.parse(await read("../docs/WORKER-LEASE-RESULTS.json"));
const namedWorkerImages = await localizedCapture("studio-named-worker");
const namedWorkers = JSON.parse(await read("../docs/TEAM-WORKERS-RESULTS.json"));
const teamConnectionImages = await localizedCapture("studio-team-connection");
const teamConnection = JSON.parse(await read("../docs/TEAM-CONNECTION-RESULTS.json"));
const cloudReviewImages = await localizedCapture("studio-cloud-review");
const cloudReview = JSON.parse(await read("../docs/CLOUD-REVIEW-RESULTS.json"));
const cloudTaskTokenImages = await localizedCapture("studio-cloud-task-token");
const cloudTaskTokens = JSON.parse(await read("../docs/CLOUD-TASK-TOKENS-RESULTS.json"));
const modelSharing = JSON.parse(await read("../docs/OPENCODE-SHARED-MODEL-RESULTS.json"));
const serviceNetworkImages = await localizedCapture("studio-service-network");
const serviceNetwork = JSON.parse(await read("../docs/SERVICE-NODE-NETWORK-RESULTS.json"));
const outsideReviewBotImages = await localizedCapture("studio-outside-review-bot");
const outsideReviewBot = JSON.parse(await read("../docs/OUTSIDE-REVIEW-BOT-RESULTS.json"));
const signedInvitationImages = await localizedCapture("studio-signed-invitation");
const signedInvitation = JSON.parse(await read("../docs/CLOUD-SIGNED-INVITATION-RESULTS.json"));
const cloudProposalImages = await localizedCapture("studio-cloud-proposals");
const cloudProposals = JSON.parse(await read("../docs/CLOUD-PROPOSALS-RESULTS.json"));
const maintenanceImages = await localizedCapture("cluster-maintenance");
const backgroundImages = await localizedCapture("cluster-background-jobs");
const diagnosticsImages = await localizedCapture("cluster-diagnostics");
const localPlacementImages = await localizedCapture("cluster-local-placement");
const clusterFlowImages = await localizedCapture("cluster-flow");
const clusterAnimations = Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const file = await readFile(new URL(`../docs/assets/cluster-flow.${language}.gif`, import.meta.url));
  return [language, `data:image/gif;base64,${file.toString("base64")}`];
})));
const ubuntuStartup = JSON.parse(await read("../docs/UBUNTU-STARTUP-PHASE-RESULTS.json"));
const journalBackends = JSON.parse(await read("../docs/ROBOT-X-JOURNAL-BACKENDS-RESULTS.json"));
const studioStartup = JSON.parse(await read("../docs/STUDIO-SIMULATOR-STARTUP-RESULTS.json"));
const hostedFollowup = JSON.parse(await read("../docs/UBUNTU-HOSTED-STARTUP-FOLLOWUP-RESULTS.json"));
const hostedStartup = JSON.parse(await read("../docs/HOSTED-SIMULATOR-STARTUP.json"));
const studioBootImages = await localizedCapture("studio-boot-stage");
const pendingChecklist = JSON.parse(await read("../docs/ROBOT-X-PENDING-RESULTS.json"));
const pendingChecklistImages = await localizedCapture("robot-x-pending");
const trafficImages = await localizedCapture("model-traffic-phone");
const queueLab = JSON.parse(await read("../docs/MODEL-CLIENT-QUEUE-RESULTS.json"));
const queueImages = await localizedCapture("model-client-wait");
const resumeImages = await localizedCapture("model-download-resume");
const measuredProfileImages = await localizedCapture("model-profile-phone");
const trainingLiveImages = await localizedCapture("studio-training-live");
const trainingLiveMovies = Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const movie = await readFile(new URL(`../docs/assets/studio-training-live.${language}.mp4`, import.meta.url));
  return [language, movie.toString("base64")];
})));
const sataLab = JSON.parse(await read("../docs/ROBOT-X-SATA-RESULTS.json"));
const comparison = modelLab.comparison;
const agentReplay = JSON.parse(await read("../docs/AGENT-JOURNAL-REPLAY-RESULTS.json"));
const agentReplayImages = await localizedCapture("agent-journal-replay");
const agentReplayMovies = Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const movie = await readFile(new URL(`../docs/assets/agent-journal-replay.${language}.mp4`, import.meta.url));
  return [language, movie.toString("base64")];
})));
const journalWriteImages = await localizedCapture("journal-write");
const journalWriteVideos = Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const media = await readFile(new URL(`../docs/assets/journal-write.${language}.mp4`, import.meta.url));
  return [language, media.toString("base64")];
})));
const hubCapacity = JSON.parse(await read("../docs/MODEL-HUB-CAPACITY-RESULTS.json"));
const hubCapacityImages = await localizedCapture("model-hub-capacity");
const cpuReplayImages = await localizedCapture("cpu-model-sql-replay");
const cpuReplayMovies = Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const movie = await readFile(new URL(`../docs/assets/cpu-model-sql-replay.${language}.mp4`, import.meta.url));
  return [language, movie.toString("base64")];
})));
const serverPanelImages = await localizedCapture("model-server-panel");
const serverPanelMovies = Object.fromEntries(await Promise.all(["en", "ru"].map(async language => {
  const movie = await readFile(new URL(`../docs/assets/model-server-panel.${language}.mp4`, import.meta.url));
  return [language, movie.toString("base64")];
})));
const prefillMicrobatch = JSON.parse(await read("../docs/MODEL-PREFILL-MICROBATCH-RESULTS.json"));
const largerTraining = JSON.parse(await read("../docs/CPU-LORA-15B-PAIRED-SUMMARY.json"));
const intentAudit = JSON.parse(await read("../docs/CPU-INTENT-AUDIT-RESULTS.json"));


function escapeMarkup(value) {
  return value.replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

function userProblems(russian) {
  const language = russian ? "ru" : "en";
  const copy = russian ? {
    title: "Какие проблемы решает Robot-System",
    introduction: "Найдите свою задачу и откройте инструкцию или запись проверки. Здесь собраны результаты для Linux x86-64 и виртуальных машин QEMU.",
    columns: ["Ваша задача", "Что можно сделать", "Что проверили"],
    roadmapLabel: "Открытые задачи и критерии проверки",
    roadmapFile: "PUBLIC-ROADMAP.md",
  } : {
    title: "Problems Robot-System solves",
    introduction: "Find your situation and open the guide or test record. These results cover Linux x86-64 and QEMU virtual machines.",
    columns: ["Your situation", "What you can do", "What we verified"],
    roadmapLabel: "Open user problems and acceptance criteria",
    roadmapFile: "PUBLIC-ROADMAP.en.md",
  };
  const headers = copy.columns.map(column => `<th scope="col" role="columnheader">${column}</th>`).join("");
  const rows = problems.map(entry => {
    const {workflow, problem, action, evidence, guideLabel, proofLabel} = entry[language];
    return `<tr role="row" id="problem-${escapeMarkup(entry.id)}">` +
      `<th scope="row" role="rowheader"><span class="problem-workflow">${escapeMarkup(workflow)}</span>${escapeMarkup(problem)}</th>` +
      `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${copy.columns[1]}</span>` +
      `<p>${escapeMarkup(action)}</p><a href="${escapeMarkup(entry.guide)}">${escapeMarkup(guideLabel)}</a></td>` +
      `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${copy.columns[2]}</span>` +
      `<p>${escapeMarkup(evidence)}</p><a href="../docs/${escapeMarkup(entry.proof)}">${escapeMarkup(proofLabel)}</a></td></tr>`;
  }).join("\n");
  return `<section class="block problem-section" id="user-problems" aria-labelledby="user-problems-title"><div class="wrap">` +
    `<header class="section-head"><h2 id="user-problems-title">${copy.title.replace("Robot-System", '<span class="product-name">Robot-System</span>')}</h2><p id="user-problems-description">${copy.introduction}</p></header>` +
    `<table class="problem-table" role="table" aria-labelledby="user-problems-title" aria-describedby="user-problems-description">` +
    `<thead role="rowgroup"><tr role="row">${headers}</tr></thead><tbody role="rowgroup">${rows}</tbody></table>` +
    `<p class="problem-roadmap"><a href="../docs/${copy.roadmapFile}#${russian ? "задачи-по-проблемам-пользователей" : "tasks-from-user-problems"}">` +
    `${copy.roadmapLabel}</a></p></div></section>`;
}

function mcpDoctorResults(russian) {
  const count = Object.keys(mcpDoctor.cases).length;
  const title = russian ? "Если MCP-клиент не видит инструменты" : "If your MCP client cannot see the tools";
  const text = russian
    ? `Команда mcp doctor показывает, где возник сбой. В ${count} проверках использовали реальное подключение stdio и читали список виртуальных устройств. Очередь заданий сохранилась.`
    : `The mcp doctor command reports where a connection failed. The ${count} checks exercised the real stdio connection and read the simulator's device list. The task queue stayed unchanged.`;
  const doc = russian ? "ROBOT-AGENTS.md#как-найти-причину-если-mcp-клиент-не-видит-инструменты"
                      : "ROBOT-AGENTS.en.md#diagnose-a-connection-that-cannot-list-tools";
  return `<section class="feature-measurements" id="mcp-connection-check"><h3>${title}</h3><p>${text}</p>` +
    `<p class="caption"><a href="../docs/${doc}">${russian ? "Команда и значения ошибок" : "Command and failure stages"}</a> · ` +
    `<a href="../docs/MCP-DOCTOR-RESULTS.json">${russian ? "Все проверки" : "All checks"}</a></p></section>`;
}

function nativeTrainingResults(russian) {
  const title = russian ? "Дообучение на хосте и в KVM" : "CPU training on the host and in KVM";
  const setup = russian ? "Qwen2.5‑0.5B · 4 потока CPU · 31,34 ГиБ" : "Qwen2.5‑0.5B · 4 CPU threads · 31.34 GiB";
  const variants = [nativeTraining.summary.native, nativeTraining.summary.guest];
  const labels = russian ? ["На хосте", "В QEMU/KVM"] : ["On the host", "In QEMU/KVM"];
  const number = new Intl.NumberFormat(russian ? "ru" : "en", {maximumFractionDigits: 2});
  const rows = variants.map((variant, index) => {
    const duration = variant.optimizer_ms.median / 1000;
    return [labels[index], duration, number.format(duration) + (russian ? " с" : " s")];
  });
  const timing = featurePlot(russian ? "Время шагов оптимизатора" : "Optimizer time", setup, rows,
    Math.max(...rows.map(([, value]) => value)));
  const details = russian
    ? "В пяти парах SHA‑256 адаптеров и число верных ответов совпали. В двух парах гость закончил оптимизацию раньше, в трёх позже. Версии Ubuntu и Python различались."
    : "In five pairs, the adapter hashes and answer counts matched. The guest optimizer finished sooner in two pairs and later in three. Ubuntu and Python versions differed.";
  return `<section class="measured-workload" id="cpu-training-native-kvm"><h3>${title}</h3>${timing}<p>${details}</p>` +
    `<p class="caption"><a href="../docs/CPU-LORA-NATIVE-KVM-RESULTS.json">${russian ? "Все прогоны" : "All runs"}</a></p></section>`;
}

function englishPage(page) {
  // Translate static text and attribute values before inlining scripts and styles.
  return page.replace(/(?<=>)[^<>]+(?=<)|(?<==")[^"]+(?=")/gu, segment => {
    const phrase = segment.trim();
    if (!/\p{Script=Cyrillic}/u.test(phrase)) return segment;
    if (!Object.hasOwn(english, phrase)) throw new Error(`Missing English translation: ${phrase}`);
    const translated = escapeMarkup(english[phrase]);
    return segment.replace(phrase, () => translated);
  })
    .replace('<html lang="ru">', '<html lang="en">')
    .replaceAll("cluster-node32.ru.png", "cluster-node32.en.png")
    .replaceAll("model-server-import-phone.ru.png", "model-server-import-phone.en.png")
    .replaceAll("studio-skills.ru.webp", "studio-skills.en.webp")
    .replaceAll("training-resume-phone.ru.png", "training-resume-phone.en.png")
    .replace('width="370" height="244"', 'width="370" height="243"')
    .replace('width="370" height="1763"', 'width="370" height="1635"')
    .replace('href="../docs/CHANGELOG.ru.md"', 'href="../CHANGELOG.md"')
    .replace('href="../docs/SHOWCASE-REVIEW.ru.md"', 'href="../docs/SHOWCASE-REVIEW.md"')
    .replace('href="../docs/PROBLEM-DRIVEN.ru.md"', 'href="../docs/PROBLEM-DRIVEN.md"')
    .replace('href="../docs/model-server-preview.html?lang=ru"', 'href="../docs/model-server-preview.html"')
    .replace(/href="\.\.\/docs\/(MODEL-SERVER(?:-DESIGN)?)\.ru\.md"/g, 'href="../docs/$1.md"')
    .replace('href="../docs/README.ru.md" hreflang="ru"', 'href="../docs/README.ru.md" lang="ru" hreflang="ru"')
    .replace('href="complete.html" lang="en" hreflang="en" data-language-switch aria-label="English site">EN',
             'href="complete.ru.html" lang="ru" hreflang="ru" data-language-switch aria-label="Русская версия">RU')
    .replace(/href="\.\.\/docs\/(CPU-TRAINING|BENCHMARKS|STUDIO|QUICKSTART|USER-GUIDE|DEMONSTRATIONS|ISO|ROBOT-AGENTS|ROBOT-SIMULATION|PUBLIC-ROADMAP|RELEASING)\.md"/g,
             'href="../docs/$1.en.md"');
}

function robotResponseMeasurements(russian) {
  const digits = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 1 });
  const { console_ready_ms: ready, journal_status_ms: journal } = robotResponse.summary.first_boot;
  const format = (value) => digits.format(value) + (russian ? " мс" : " ms");
  const environment = russian ? "Медианы пяти загрузок · QEMU/KVM · 1 vCPU · 256 МиБ"
    : "Five boots, median · QEMU/KVM · 1 vCPU · 256 MiB";
  const rows = [[russian ? "До консоли Robot X" : "Robot X console ready", ready.median],
                [russian ? "Ответ журнала" : "Journal status reply", journal.median]];
  return '<dl class="studio-measurements robot-x-response-measurements">' +
    rows.map(([label, value]) => '<div><dt>' + label + '</dt><dd>' + format(value) + '</dd></div>').join("") +
    '</dl><p>' + environment + ' · <a href="../docs/ROBOT-X-RESPONSE.json">' +
    (russian ? "Все замеры" : "All samples") + '</a></p>';
}

function pairedRobotMeasurements(russian) {
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 1 });
  const labels = {
    first_boot: russian ? "Первый запуск" : "First boot",
    cold_reopen: russian ? "Повторная загрузка" : "Cold reopen",
    console_ready_ms: russian ? "До консоли" : "Console ready",
    journal_status_ms: russian ? "Ответ журнала" : "Journal reply",
  };
  const plots = (profile) => Object.entries(robotPaired.summary[profile].after).map(([stage, values]) => {
    const rows = Object.entries(values).map(([metric, after]) => {
      const before = robotPaired.summary[profile].before[stage][metric];
      const max = Math.max(before.median, after.median);
      const bars = [["before", before, "preview.1"], ["after", after, "preview.2"]].map(([style, value, tag]) =>
        `<div class="bench-row ${style}"><span>${tag}</span><i aria-hidden="true" style="--value:${value.median / max}"></i>` +
        `<b>${format.format(value.median)} ${russian ? "мс" : "ms"}</b></div>`).join("");
      return `<figure class="bench"><figcaption><strong>${labels[stage]} · ${labels[metric]}</strong></figcaption>${bars}</figure>`;
    }).join("");
    return `<div class="split">${rows}</div>`;
  }).join("");
  const count = robotPaired.samples.populated.before.length;
  const title = russian ? "Отклик Robot X с 96 задачами" : "Robot X response with 96 tasks";
  const details = russian ? "Замеры со стандартным чек-листом" : "Standard checklist measurements";
  const method = russian ? `Медианы ${count} повторов на версию · QEMU/KVM · 1 vCPU · 256 МиБ`
    : `${count} repetitions per version, median · QEMU/KVM · 1 vCPU · 256 MiB`;
  const raw = russian ? "Исходные замеры и диапазоны" : "Raw results and ranges";
  return `<section class="robot-paired" id="kernel-paired-results"><h3>${title}</h3><p>${method} · ` +
    `<a href="../docs/ROBOT-X-PAIRED-RESPONSE.json">${raw}</a></p>${plots("populated")}` +
    `<details><summary>${details}</summary>${plots("standard")}</details></section>`;
}

function sataLabResults(russian) {
  const kvm = sataLab.checks.findLast(result => result.accelerator === "kvm");
  const tcg = sataLab.checks.findLast(result => result.accelerator === "tcg");
  const scope = russian
    ? "В отдельной сборке Robot X проверили, как журнал ведёт себя на эмулированном диске SATA. Обычный установщик QEMU использует VirtIO."
    : "A separate Robot X build exercised the journal on an emulated SATA disk. The standard QEMU installer uses VirtIO.";
  const rows = [
    [russian ? "Чек-лист, заметка и сеанс после выключения" : "Checklist, note and session after power-off",
      result => Object.values(result.cold_disk_recovery).every(Boolean) && result.unchanged_on_reopen],
    [russian ? "Чужой серийный номер" : "Unexpected disk serial",
      result => result.refused_untagged_disk && result.untagged_disk_unchanged],
    [russian ? "Неподходящий формат журнала" : "Unexpected journal format",
      result => result.refused_wrong_format && result.wrong_format_unchanged],
  ];
  const pass = russian ? "Пройдено" : "Passed";
  const failed = russian ? "Сбой" : "Failed";
  const table = rows.map(([label, check]) => `<tr><th scope="row">${label}</th>` +
    [kvm, tcg].map(result => `<td>${check(result) ? pass : failed}</td>`).join("") + "</tr>").join("");
  const raw = russian ? "Файлы проверки и точный профиль" : "Recorded results and exact profile";
  const design = russian ? "Что делает драйвер" : "How the driver works";
  const guide = russian ? "ARCHITECTURE.md#проверка-диска-sata-в-qemu" : "ARCHITECTURE.en.md#qemu-sata-journal-experiment";
  const heading = russian ? "Журнал Robot X на другом виртуальном диске" : "The Robot X journal on another virtual disk";
  const boundary = russian
    ? "Оба неподходящих образа остались побайтно неизменными. VMware и физические диски требуют отдельных проверок."
    : "Both rejected disk images remained byte-for-byte unchanged. VMware and physical disks require separate checks.";
  return `<section class="feature-measurements" id="robot-x-sata-results" aria-labelledby="robot-x-sata-title">` +
    `<h3 id="robot-x-sata-title">${heading}</h3><p>${scope}</p>` +
    `<table class="sata-results"><thead><tr><th scope="col">${russian ? "Проверка" : "Check"}</th>` +
    "<th scope=\"col\">KVM</th><th scope=\"col\">TCG</th></tr></thead>" +
    `<tbody>${table}</tbody></table><p class="caption">${boundary} ` +
    `<a href="../docs/ROBOT-X-SATA-RESULTS.json">${raw}</a> · <a href="../docs/${guide}">${design}</a></p></section>`;
}

function journalBackendResults(russian) {
  const title = russian ? "Что сохраняется после ошибки диска" : "What survives a disk error";
  const intro = russian
    ? `В QEMU провели ${journalBackends.boot_commands_observed} загрузок. После неполной последней записи смогли добавить новую. При повреждении в середине сохранили исходный образ. Когда запись зависла, Robot X не подтвердил её, а предыдущая заметка открылась после перезапуска.`
    : `The QEMU tests ran ${journalBackends.boot_commands_observed} boots. Robot X could append after an interrupted final record and kept the original image intact when damage was in the middle. When a write stalled, Robot X withheld confirmation and recovered the earlier note after reboot.`;
  const cells = journalBackends.attempts.map(row => {
    const legacy = row.legacy_support === "direct_read"
      ? (russian ? "Читается напрямую" : "Read directly")
      : (russian ? "Нужна копия нового формата" : "Use a migrated copy");
    const controller = row.transport === "virtio" ? "VirtIO" : "AHCI";
    return `<tr><th scope="row">${controller} · ${row.accelerator.toUpperCase()}</th><td>${row.cold_boots}</td><td>${legacy}</td></tr>`;
  }).join("");
  const limits = russian
    ? "Это проверка виртуальных контроллеров QEMU. Физические контроллеры и VMware предстоит проверить отдельно."
    : "These runs cover virtual controllers in QEMU. Physical controllers and VMware need separate checks.";
  const guide = russian ? "ARCHITECTURE.md#ошибки-консоли-и-восстановление-журнала" : "ARCHITECTURE.en.md#console-error-policy-and-journal-recovery";
  const language = russian ? "ru" : "en";
  const studio = russian
    ? "Studio оставляет текст в форме до подтверждения и показывает предупреждение рядом с полем."
    : "Studio keeps your text in the form until the guest confirms the save and shows the warning beside the field.";
  const replay = russian ? "Консоль Robot X после зависшей записи" : "The Robot X console after a stalled write";
  const media = `<figure class="fixes-preview" id="journal-write-replay"><video id="journal-write-video" width="540" height="680" ` +
    `controls playsinline preload="none" aria-label="${replay}" poster="data:image/png;base64,${journalWriteImages[language]}">` +
    `<source id="journal-write-source" type="video/mp4" src="data:video/mp4;base64,${journalWriteVideos[language]}"></video>` +
    `<figcaption>${russian ? "Вывод двух реальных запусков QEMU/KVM. Паузы сокращены." : "Output from two QEMU/KVM runs. Pauses are shortened."} ` +
    `<a href="../docs/assets/journal-write.${language}.gif">GIF</a> · <a href="../docs/ROBOT-X-JOURNAL-REPLAY-RESULTS.json">${russian ? "Строки консоли" : "Console excerpts"}</a></figcaption></figure>`;
  return `<section class="feature-measurements" id="robot-x-journal-backends" aria-labelledby="journal-backends-title">` +
    `<h3 id="journal-backends-title">${title}</h3><p>${intro}</p><table class="sata-results"><thead><tr>` +
    `<th scope="col">${russian ? "Контроллер" : "Controller"}</th><th scope="col">${russian ? "Загрузок" : "Boots"}</th>` +
    `<th scope="col">${russian ? "Старый журнал" : "Legacy journal"}</th></tr></thead><tbody>${cells}</tbody></table>` +
    `<p class="caption">${limits} <a href="../docs/${guide}">${russian ? "Как повторить" : "Repeat the test"}</a> · ` +
    `<a href="../docs/ROBOT-X-JOURNAL-BACKENDS-RESULTS.json">${russian ? "Прогоны и проверенные условия" : "Runs and checked conditions"}</a></p>${media}` +
    `<p class="caption">${studio} <a href="../docs/STUDIO-JOURNAL-WRITE-RESULTS.json">${russian ? "Проверка панели" : "Studio verification"}</a></p></section>`;
}

function featurePlot(title, subtitle, rows, maximum) {
  const bars = rows.map(([label, value, measurement]) =>
    `<div class="bench-row"><span>${label}</span><i aria-hidden="true" style="--value:${value / maximum}"></i><b>${measurement}</b></div>`).join("");
  return `<figure class="bench"><figcaption><strong>${title}</strong><small>${subtitle}</small></figcaption>${bars}</figure>`;
}

function largeCpuModelResults(russian) {
  const heading = russian ? "Две большие модели в VM с 64 ГиБ" : "Two large models in a 64 GiB VM";
  const conditions = russian
    ? "QEMU/KVM · Intel Core i5‑13400F · 6 vCPU · CPU · контекст 8192"
    : "QEMU/KVM · Intel Core i5‑13400F · 6 vCPUs · CPU only · 8,192 context";
  const intro = russian
    ? "Проверили две модели Q8_0 на одинаковых заданиях. Каждая модель работала одна в новой VM. В таблице видны пройденные проверки, время полного ответа и скорость генерации."
    : "Two Q8_0 models attempted the same tasks. Each model ran alone in a fresh VM. The table shows the checks passed, end-to-end response time, and generation speed.";
  const labels = {
    queue_sql: russian ? "SQL для отчёта по очереди" : "Queue report in SQL",
    memory_schedule: russian ? "Расписание с лимитом RAM" : "RAM-constrained schedule",
    incident_readback: russian ? "Разбор сбоев по журналам" : "Incident analysis from logs",
  };
  const models = largeCpuModels.models;
  const number = new Intl.NumberFormat(russian ? "ru" : "en", {maximumFractionDigits: 2});
  const memoryUnit = russian ? " ГиБ" : " GiB";
  const speedUnit = russian ? " ток./с" : " tok/s";
  const missing = russian ? "Замер отсутствует" : "No observation";
  const modelPlots = [
    [russian ? "Пик памяти процесса" : "Peak process RSS",
      model => model.memory_observed_kib == null ? null : model.memory_observed_kib / (1024 * 1024), memoryUnit,
      largeCpuModels.configuration.virtual_ram_gib],
    [russian ? "Медианная скорость генерации движка" : "Median engine generation speed",
      model => model.observed_decode_median, speedUnit],
  ].map(([title, value, unit, scale]) => {
    const observed = models.map(model => [model.name, value(model)]).filter(([, metric]) => Number.isFinite(metric));
    if (!observed.length) return "";
    return featurePlot(title, conditions, observed.map(([name, metric]) => [name, metric, number.format(metric) + unit]),
      scale ?? Math.max(...observed.map(([, metric]) => metric)));
  }).join("");
  const scenarioRows = Object.entries(labels).map(([id, label]) => {
    const cells = models.map(model => {
      const task = model.tasks.find(task => task.id === id);
      const score = task ? task.score.join("/") : missing;
      const duration = task?.wall_s == null ? "" : number.format(task.wall_s) + (russian ? " с" : " s");
      const speed = task?.generated_tokens_s == null ? "" : number.format(task.generated_tokens_s) + speedUnit;
      const stats = [duration, speed].filter(Boolean).join(" · ");
      return `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${escapeMarkup(model.name)}</span>` +
        `<strong>${escapeMarkup(score)}</strong>${stats ? `<p>${escapeMarkup(stats)}</p>` : ""}</td>`;
    }).join("");
    return `<tr role="row"><th scope="row" role="rowheader">${label}</th>${cells}</tr>`;
  }).join("");
  const outcomes = models.filter(model => model.status !== "measured").map(model => {
    const status = russian ? "Сценарий остался без полного замера. Этап и причина указаны в отчёте."
      : "This model lacks a complete measurement. The report records the phase and reason.";
    return `<p>${escapeMarkup(model.name)} · ${status}</p>`;
  }).join("");
  const limit = largeCpuModels.configuration.max_reply_tokens;
  const clippedSchedule = models.filter(model => model.tasks.some(task =>
    task.id === "memory_schedule" && !task.plain_json && task.finish === "length" && task.score[0] === 0));
  const clippedNames = new Intl.ListFormat(russian ? "ru" : "en").format(clippedSchedule.map(model => model.name));
  const scheduleNote = clippedSchedule.length === 0 ? "" : russian
    ? `Исчерпан лимит в ${limit} токенов до корректного расписания в JSON (${clippedNames}).`
    : `${clippedNames} reached the ${limit}-token limit before producing a valid schedule in JSON.`;
  const noVisibleAnswers = models.filter(model => model.tasks.length > 0 &&
    model.tasks.every(task => task.first_visible_s == null && task.reasoning_chars > 0 && task.finish === "length"));
  const noVisibleNames = new Intl.ListFormat(russian ? "ru" : "en").format(noVisibleAnswers.map(model => model.name));
  const visibleNote = noVisibleAnswers.length === 0 ? "" : russian
    ? `Во всех заданиях ${noVisibleNames} генерировала только рассуждение, без видимого ответа.`
    : `Across all tasks, ${noVisibleNames} generated reasoning only and no visible answer.`;
  const notes = russian
    ? "В таблице по одному прогону на задание. Пик RSS — память процесса llama.cpp. Полное время включает обработку запроса."
    : "The table has one run per task. Peak RSS measures the llama.cpp process. End-to-end time includes prompt processing.";
  const report = russian ? "Условия, ответы и проверка" : "Settings, answers, and scoring";
  const raw = russian ? "Данные всех прогонов" : "All run data";
  const guide = russian ? "CPU-LARGE-MODELS.md" : "CPU-LARGE-MODELS.en.md";
  const tableTitle = russian ? "Баллы, время ответа и скорость по задачам" : "Scores, end-to-end time, and speed by task";
  const lang = russian ? "ru" : "en";
  const replay = russian ? "Повтор двух прогонов задачи на SQL" : "Replay of the two SQL task runs";
  const replayCaption = russian
    ? "Отдельные записи на общей шкале времени. Воспроизведение ускорено в 32 раза."
    : "The two separate runs use a shared timeline. Playback is sped up 32×.";
  const gif = russian ? "Скачать GIF" : "Download the GIF";
  const playback = `<figure class="studio-preview model-server-preview">` +
    `<video id="cpu-model-sql-replay" width="960" height="540" controls playsinline preload="none" aria-label="${replay}" ` +
    `poster="data:image/png;base64,${cpuReplayImages[lang]}">` +
    `<source id="cpu-model-sql-replay-source" type="video/mp4" src="data:video/mp4;base64,${cpuReplayMovies[lang]}"></video>` +
    `<figcaption>${replayCaption} <a href="../docs/assets/cpu-model-sql-replay.${lang}.gif">${gif}</a></figcaption></figure>`;
  return `<section class="feature-measurements" id="large-cpu-models" aria-labelledby="large-cpu-models-title">` +
    `<h3 id="large-cpu-models-title">${heading}</h3><p>${intro}</p><div class="model-server-plots">${modelPlots}</div>` +
    `<table class="problem-table" role="table" aria-label="${tableTitle}"><thead role="rowgroup"><tr role="row">` +
    `<th scope="col" role="columnheader">${russian ? "Задача" : "Task"}</th>` +
    models.map(model => `<th scope="col" role="columnheader">${escapeMarkup(model.name)}</th>`).join("") +
    `</tr></thead><tbody role="rowgroup">${scenarioRows}</tbody></table>${outcomes}` +
    `<p class="caption">${escapeMarkup(visibleNote)} ${escapeMarkup(scheduleNote)} ${notes}</p>` +
    playback +
    `<p class="caption"><a href="../docs/${guide}">${report}</a> · <a href="../docs/LARGE-CPU-MODEL-RESULTS.json">${raw}</a></p></section>`;
}

function largeCpuTuningResults(russian) {
  const {qwen_mtp: mtp, flint_long: flint, qwen_schedule_schema: schema,
    product_proxy_traffic: proxy, opencode_client_probe: client} = largeCpuTuning;
  const number = new Intl.NumberFormat(russian ? "ru" : "en", {maximumFractionDigits: 2});
  const cpuScope = russian ? "QEMU/KVM · 64 ГиБ · 6 vCPU · контекст 8192" : "QEMU/KVM · 64 GiB · 6 vCPUs · 8,192 context";
  const tps = russian ? " ток./с" : " tok/s";
  const sec = russian ? " с" : " s";
  const standard = largeCpuModels.models.find(model => model.id === "qwen38");
  const flintBase = largeCpuModels.models.find(model => model.id === "flint11");
  const qwenRate = mtp.observed_median_generation_tokens_s;
  const plot = featurePlot(russian ? "Qwen3.8 · скорость генерации" : "Qwen3.8 · generation speed", cpuScope, [
    [russian ? "Обычный режим" : "Standard", standard.observed_decode_median, number.format(standard.observed_decode_median) + tps],
    ["MTP", qwenRate, number.format(qwenRate) + tps],
  ], Math.max(standard.observed_decode_median, qwenRate));
  const qualityPlot = flint?.status === "measured" ? featurePlot(
    russian ? "Flint 1.1 · пройденные проверки" : "Flint 1.1 · checks passed", cpuScope, [
      [russian ? "Лимит 480 токенов" : "480-token cap", flintBase.exact_checks_total[0], flintBase.exact_checks_total.join("/")],
      [russian ? "Лимит 4096 токенов" : "4,096-token cap", flint.checks[0], flint.checks.join("/")],
    ], flintBase.exact_checks_total[1]) : "";
  const headline = russian ? "Что изменили MTP и лимит ответа" : "What MTP and the output limit changed";
  const labelFor = {
    queue_sql: russian ? "SQL для отчёта" : "Queue report SQL",
    memory_schedule: russian ? "Расписание с лимитом RAM" : "RAM-constrained schedule",
    incident_readback: russian ? "Разбор сбоев" : "Incident analysis",
  };
  const firstLabel = russian ? "Первый текст" : "First text";
  const totalLabel = russian ? "Полный ответ" : "End-to-end";
  const resultLabel = russian ? "Проверки" : "Checks";
  const textTime = time => time == null ? "—" : number.format(time) + sec;
  const flintProfile = russian ? "Flint 1.1 · лимит 4096" : "Flint 1.1 · 4,096-token cap";
  const subjects = [["Qwen3.8 · MTP", mtp], [flintProfile, flint]].filter(([, run]) => run?.cases.length > 0);
  const tableRows = subjects.flatMap(([name, run]) => run.cases.map(row =>
    `<tr role="row"><th scope="row" role="rowheader">${labelFor[row.id]}<p class="caption">${name}</p></th>` +
    `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${resultLabel}</span>${row.score.join("/")}</td>` +
    `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${firstLabel}</span>${textTime(row.first_visible_s)}</td>` +
    `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${totalLabel}</span>${textTime(row.wall_s)}</td></tr>`)).join("");
  const table = `<details><summary>${russian ? "Проверки и время по заданиям" : "Checks and times by task"}</summary>` +
    `<table class="problem-table" role="table"><thead role="rowgroup"><tr role="row">` +
    `<th scope="col" role="columnheader">${russian ? "Задача" : "Task"}</th>` +
    [resultLabel, firstLabel, totalLabel].map(label => `<th scope="col" role="columnheader">${label}</th>`).join("") +
    `</tr></thead><tbody role="rowgroup">${tableRows}</tbody></table></details>`;
  const mtpNote = russian
    ? "Qwen с MTP прошла те же 9 из 13 проверок. Полное время сократилось во всех трёх заданиях, а первый текст появлялся позже."
    : "Qwen with MTP passed the same 9 of 13 checks. All three requests finished sooner, while visible text began later.";
  const schemaRun = schema.corrected_attempt;
  const schemaNote = schemaRun?.case?.stream_done
    ? (russian ? `Поправили JSON-схему после отказа движка. Повтор расписания дал ${schemaRun.case.score.join("/")} проверок.`
      : `We corrected the JSON schema after the engine rejected it. The schedule retry passed ${schemaRun.case.score.join("/")} checks.`)
    : (russian ? "Движок отклонил первый вариант JSON-схемы до генерации. Отчёт содержит точную причину и статус повтора."
      : "The engine rejected the first JSON schema before generation. The report records the exact cause and retry status.");
  const clientNote = client?.passed
    ? (russian ? "В панели можно выбрать лимит перед экспортом настроек. OpenCode 1.19.0 отправил оба проверенных значения, 1024 и 4096."
      : "Set the limit in the dashboard before exporting. OpenCode 1.19.0 sent both tested values, 1,024 and 4,096.")
    : "";
  const bounded = largeCpuTuning.flint_reasoning_budget?.case;
  const boundedNote = bounded ? (russian
    ? `Отдельный лимит рассуждения 1024 дал Flint ${bounded.score.join("/")} проверок SQL за ${number.format(bounded.wall_s)} с.`
    : `A separate 1,024-token reasoning limit let Flint pass ${bounded.score.join("/")} SQL checks in ${number.format(bounded.wall_s)} s.`) : "";
  const proxyNote = proxy?.accepted_observation
    ? (russian ? "На реальном запросе к Flint панель сохранила факт исчерпания лимита до ответа без записи текста."
      : "On a live Flint request, the dashboard recorded the limit before reply without retaining response text.")
    : "";
  const report = russian ? "Методика и настройки" : "Method and settings";
  const guide = russian ? "CPU-LARGE-MODELS.md#повторные-прогоны" : "CPU-LARGE-MODELS.en.md#follow-up-runs";
  const raw = russian ? "Время, токены и ответы" : "Timings, tokens, and answers";
  return `<section id="large-cpu-followups" class="feature-measurements" aria-labelledby="large-cpu-followups-title">` +
    `<h3 id="large-cpu-followups-title">${headline}</h3><div class="model-server-plots">${plot}${qualityPlot}</div><p>${mtpNote}</p>` +
    `${table}<p class="caption">${escapeMarkup(schemaNote)} ${escapeMarkup(boundedNote)} ${clientNote} ${proxyNote}</p>` +
    `<p class="caption"><a href="../docs/${guide}">${report}</a> · <a href="../docs/LARGE-CPU-MODEL-FOLLOWUP-RESULTS.json">${raw}</a></p></section>`;
}

function modelClusterPreview(russian) {
  const word = (en, ru) => russian ? ru : en;
  const fmt = new Intl.NumberFormat(russian ? "ru" : "en", {maximumFractionDigits: 2});
  const gib = bytes => fmt.format(bytes / 1024 ** 3) + word(" GiB", " ГиБ");
  const title = word("One center for Model Server nodes", "Один центр для нод Model Server");
  const caption = word(
    "The preview uses these two verified GGUF identities and an illustrative node inventory. Open a placement to see why a node would be chosen.",
    "В примере используются две проверенные модели GGUF и тестовые сведения о нодах. Откройте вариант, чтобы увидеть, почему выбрана нода.");
  const gates = {
    ram: word("Insufficient RAM", "Мало RAM"),
    disk: word("Insufficient disk", "Мало места"),
    heartbeat_outside_window: word("Stale report", "Отчёт устарел"),
    engine_mismatch: word("Engine build differs", "Другая версия движка"),
    node_busy: word("Node busy", "Нода занята"),
    node_offline: word("Node offline", "Нода отключена"),
    node_draining: word("In maintenance", "Обслуживание"),
  };
  const headers = [word("Node", "Нода"), word("Engine RAM budget", "Бюджет RAM"), word("Missing files", "Передать"), word("Plan", "Решение")];
  const storage = clusterPreview.local_sync;
  const syncFigure = featurePlot(
    word("Bytes transferred for the sample package", "Передача файлов тестового комплекта"),
    word("Local sync test · two synthetic artifacts", "Локальная проверка · два синтетических файла"), [
      [word("Full package", "Весь комплект"), storage.fixture_bytes, fmt.format(storage.fixture_bytes / 1024 ** 2) + word(" MiB", " МиБ")],
      [word("After changing the source", "После смены источника"), storage.bytes_copied_after_reassignment, "0" + word(" MiB", " МиБ")],
    ], storage.fixture_bytes);
  const profiles = clusterPreview.placement.map(entry => {
    const report = entry.report;
    const rows = report.candidates.map(node => {
      const decision = report.selected_nodes.includes(node.node) ? word("Selected", "Выбрана")
        : node.eligible ? word("Eligible", "Подходит") : node.reasons.map(reason => gates[reason]).join(" · ");
      return `<tr role="row"><th scope="row" role="rowheader">${escapeMarkup(node.node)}</th>` +
        [gib(node.engine_budget_bytes), gib(node.download_bytes), decision].map((value, index) =>
          `<td role="cell"><span class="problem-mobile-label" aria-hidden="true">${headers[index + 1]}</span>${escapeMarkup(value)}</td>`).join("") + "</tr>";
    }).join("");
    const estimate = word("Estimated minimum for admission", "Оценка памяти для проверки");
    return `<details><summary>${escapeMarkup(entry.identity)} · ${gib(report.estimated_ram_bytes)}</summary>` +
      `<p class="caption">${estimate} · ${gib(report.estimated_ram_bytes)}. ${word("Context", "Контекст")} ${fmt.format(report.context)}.</p>` +
      `<table class="problem-table" role="table"><thead role="rowgroup"><tr role="row">` +
      headers.map(label => `<th scope="col" role="columnheader">${label}</th>`).join("") +
      `</tr></thead><tbody role="rowgroup">${rows}</tbody></table></details>`;
  }).join("");
  const proof = word(
    "The local test resumed 64 KiB, reused the same package after a datastore change, and reopened the custom image with verified checksums. Altered and truncated images were refused.",
    "Локальная проверка продолжила загрузку с 64 КиБ, использовала тот же комплект после смены хранилища и повторно открыла собственный образ с проверкой хешей. Изменённый и обрезанный образы получили отказ.");
  const guest = clusterPreview.guest_volume?.boots.length === 2
    ? word(" Two separate Ubuntu boots in QEMU/KVM verified that same read-only VirtIO image.",
           " Такой же образ дважды открыт и сверён в Ubuntu на отдельном диске VirtIO только для чтения.")
    : "";
  const registry = clusterPreview.local_registry?.snapshot_opened
    ? word(" The local registry restored both planned reservations from its SQLite snapshot.",
           " Снимок локального реестра SQLite открылся с обоими резервированиями.")
    : "";
  const move = word("Plan a node move, Server relocation, or Node promotion", "Перенос ноды, смена сервера и повышение ноды");
  const target = word("MODEL-CLUSTER.en.md", "MODEL-CLUSTER.md");
  const quickstart = word("CLUSTER-QUICKSTART.en.md", "CLUSTER-QUICKSTART.md");
  const lang = russian ? "ru" : "en";
  const live = clusterNodeLive.node;
  const transferSeconds = fmt.format(live.transfer_seconds) + word(" s", " с");
  const readySeconds = fmt.format(live.initial_install_seconds) + word(" s", " с");
  const liveTitle = word("A real 32 GiB Node receives its model from Main", "Как нода с 32 ГиБ получает модель от Main");
  const liveSummary = word(
    `Main checked and sent Qwen3.8 27B Q4_K_M in ${transferSeconds}. The Node activated it in ${readySeconds} and answered via the gateway. One local QEMU/KVM guest, six vCPUs, 8,192 context.`,
    `Main проверил и передал модель Qwen3.8 27B Q4_K_M за ${transferSeconds}. Нода запустила её за ${readySeconds} и ответила через шлюз. В опыте одна ВМ QEMU/KVM, шесть vCPU, контекст 8192.`);
  const screenshot = word("The live Model Server panel shows an active model and memory", "На живой панели Model Server видны активная модель и память");
  const flowEvidence = `<figure class="bench" id="cluster-flow"><img id="cluster-flow-preview" width="980" height="580" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${clusterFlowImages[lang]}" data-gif="${clusterAnimations[lang]}" alt="${word("OpenCode connects to a central Main Server, which routes to the surrounding nodes", "OpenCode подключается к Main Server в центре, а он распределяет запросы по нодам")}">` +
    `<figcaption><button type="button" class="copy-command" id="cluster-play" aria-controls="cluster-flow-preview" aria-pressed="false" hidden>${word("Cluster animation", "Анимация кластера")}</button> ` +
    `<a href="../docs/assets/cluster-flow.${lang}.gif">${word("Open the GIF", "Открыть GIF")}</a>` +
    `<small>${word("Node 01 comes from the live test. Other nodes illustrate the topology.", "Node 01 проверена вживую. Остальные ноды показывают устройство кластера.")}</small></figcaption></figure>`;
  const stages = [
    ["deployment", word("Model deployment", "Передача модели"), word(
      `Main sends an eligible package to the Node. The live 32 GiB node received it in ${transferSeconds} and activated the model in ${readySeconds}.`,
      `Main отправляет проверенный комплект на подходящую ноду. В опыте нода с 32 ГиБ получила модель за ${transferSeconds} и запустила её за ${readySeconds}.`)],
    ["request", word("Client request", "Запрос OpenCode"), word(
      "OpenCode calls Main. Main routes the model ID to a ready Node and relays its streamed response.",
      "OpenCode отправляет запрос на Main. Main направляет его на готовую ноду с выбранной моделью и возвращает потоковый ответ.")],
    ["overload", word("Busy node or refusal", "Очередь и отказ"), word(
      "One request can wait at Main. If the queue is occupied, the next caller gets 429. If a Node reports a context rejection, Main returns the token counts.",
      "На Main может ждать один запрос. Если очередь занята, следующий клиент получает 429. При отказе по контексту Main возвращает число токенов и предел ноды.")],
  ];
  const stageButtons = stages.map(([id, name]) => '<button class="chip" type="button" aria-controls="cluster-stage-' +
    id + '" aria-pressed="false">' + name + '</button>').join("");
  const stageText = stages.map(([id, name, description]) => '<div class="cluster-stage" id="cluster-stage-' + id + '">' +
    '<h4>' + name + '</h4><p>' + description + '</p></div>').join("");
  const diagramStages = '<div class="showcase-switch" data-showcase-switch data-transition="true" role="group" aria-label="' +
    word("Explore cluster stages", "Этапы работы кластера") + '" hidden>' + stageButtons + '</div>' + stageText;
  const lessons = `<details id="cluster-lessons"><summary>${word("What failed and how Main handles it", "С какими сбоями столкнулись и как Main их обрабатывает")}</summary><ul>` +
    `<li>${word("OpenCode sent two overlapping calls. Main now holds one waiting request per model while each Node serves one stream.", "OpenCode прислал два запроса одновременно. Main ждёт с одним запросом в очереди, пока нода обслуживает один поток.")}</li>` +
    `<li>${word("OpenCode Build sent 16,531 input tokens to an 8,192-token deployment. Main reports the context limit. A compact client profile is available for this size of Node.", "OpenCode Build отправил 16 531 входной токен на ноду с контекстом 8192. Main сообщает предел контекста. Для такой ноды подходит компактный профиль клиента.")}</li>` +
    `<li>${word("Workstation blocked the guest startup with error -19. A QEMU/KVM NAT guest passed DNS and external HTTPS checks.", "Workstation остановил запуск гостя с ошибкой -19. Гость QEMU/KVM с NAT прошёл проверки DNS и внешнего HTTPS.")}</li>` +
    `</ul></details>`;
  const liveEvidence = `<div id="cluster-node32"><h4>${liveTitle}</h4><p>${liveSummary}</p>` +
    `<figure class="bench"><img id="cluster-node32-preview" width="880" height="740" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${clusterNodeImages[lang]}" alt="${screenshot}"><figcaption>` +
    `<a href="../docs/assets/cluster-node32.${lang}.gif">${word("Watch the GIF", "Смотреть GIF")}</a> · ` +
    `<a href="../docs/${quickstart}">${word("Setup guide", "Инструкция по настройке")}</a> · ` +
    `<a href="../docs/CLUSTER-NODE32-RESULTS.json">${word("Timings and task results", "Замеры и результаты задач")}</a></figcaption></figure></div>`;
  return `<section class="feature-measurements" id="model-cluster" aria-labelledby="model-cluster-title">` +
    `<h3 id="model-cluster-title">${title}</h3>${studioMainCase(russian)}${mainBotNodeCase(russian)}${nodeMaintenanceCase(russian)}${nodeBackgroundCase(russian)}${nodeLocalPlacementCase(russian)}${nodeDiagnosticsCase(russian)}${cloudAssistantCase(russian)}${flowEvidence}${diagramStages}${liveEvidence}${lessons}<p>${caption}</p>${profiles}${syncFigure}<p>${proof}${guest}${registry}</p>` +
    `<p class="caption"><a href="../docs/${target}">${move}</a> · ` +
    `<a href="../docs/CLUSTER-PREVIEW-RESULTS.json">${word("Recorded checks", "Данные проверок")}</a></p></section>`;
}

function studioMainCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const language = russian ? "ru" : "en";
  const guide = word("STUDIO.en.md#open-the-cluster-panel-from-studio", "STUDIO.md#открыть-панель-кластера-из-studio");
  const heading = word("Open the cluster panel from Viewfinder Studio", "Откройте панель кластера из Viewfinder Studio");
  const description = word(
    "In Studio, open Setup and select Open cluster panel. Studio prepares a local Main. From there, add a computer you can access over SSH.",
    "В Studio откройте «Установка» и нажмите «Открыть панель кластера». Studio подготовит локальный Main. В нём можно добавить компьютер, доступный по SSH.");
  const caption = word("Main ready to add its first Node", "Main готов к подключению первой ноды");
  return `<section class="feature-measurements" id="studio-open-main" aria-labelledby="studio-open-main-heading">` +
    `<h4 id="studio-open-main-heading">${heading}</h4><div class="fixes-update"><div><p>${description}</p>` +
    `<p><a href="../docs/${guide}">${word("Read the setup steps", "Посмотреть шаги настройки")}</a> · ` +
    `<a href="../docs/assets/studio-open-main.${language}.gif">${word("Watch the browser recording", "Открыть запись экрана")}</a> · ` +
    `<a href="../docs/STUDIO-OPEN-MAIN-RESULTS.json">${word("Browser test results", "Результаты проверки")}</a></p></div>` +
    `<figure class="bench"><img id="studio-open-main-preview" width="390" height="844" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${studioMainImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure></div></section>`;
}

function studioMCPNodeCase(russian) {
  const language = russian ? "ru" : "en";
  const guide = russian ? "CLUSTER-MCP.md" : "CLUSTER-MCP.en.md";
  const heading = russian ? "Агенты получают общие инструкции и навыки" : "Give your agents the same instructions and skills";
  const description = russian
    ? "Откройте MCP Node в разделе «Установка», запустите её и передайте клиенту адрес и ключ. До загрузки первой модели можно проверить, что клиент прочитал инструкции и навыки."
    : "Open MCP Node in Setup, start it, and give your client the address and access key. Before loading a model, you can verify that the client reads both the instructions and the skill files.";
  const result = russian
    ? "В отдельной проверке живой Main показал две готовые ноды. Доступ к сведениям о них проверили для двух профилей с разными правами."
    : "In a separate live check, Main reported two ready Nodes. We checked fleet visibility for two profiles with different permissions.";
  const caption = russian ? "Viewfinder Studio сразу после запуска, до подключения моделей" : "Viewfinder Studio before any models are attached";
  const guideLabel = russian ? "Подключить агента" : "Connect an agent";
  const testLabel = russian ? "Результаты проверки" : "Verification results";
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-mcp-node" aria-labelledby="studio-mcp-node-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-mcp-node-heading">${heading}</h3><p>${description}</p><p>${result}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}#mcp-node">${guideLabel}</a><a href="../docs/CLUSTER-MCP-NODE-RESULTS.json">${testLabel}</a></div></div>` +
    `<figure class="bench"><img id="studio-mcp-node-preview" width="370" height="${russian ? 536 : 404}" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${studioMCPNodeImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioServiceNodeCase(russian) {
  const language = russian ? "ru" : "en";
  const heading = russian ? "Одна очередь для команды агентов" : "Give the team one task queue";
  const description = russian
    ? "Запустите Service Node в Studio. Опишите результат задачи и выдайте каждому агенту свой ключ. Это позволяет команде брать работу из одной очереди."
    : "Start Service Node in Studio. Describe the outcome and give each worker its own key. The team can then pick up work from one queue.";
  const result = russian
    ? "В живом тесте два клиента запросили одну задачу, и она досталась одному. После перезагрузки Ubuntu сохранились запись задачи и заметка Basic Memory."
    : "In a live check, two clients competed for the same task and one received it. The task log and the Basic Memory note were recovered after rebooting Ubuntu.";
  const caption = russian ? "Экран Service Node после проверки сервисов" : "Service Node after the connection check";
  const guideLabel = russian ? "Настроить Service Node" : "Set up Service Node";
  const evidence = russian ? "Шаги и результаты теста" : "Test steps and results";
  const guide = russian ? "SERVICE-NODE.md" : "SERVICE-NODE.en.md";
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-service-node" aria-labelledby="studio-service-node-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-service-node-heading">${heading}</h3><p>${description}</p><p>${result}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${guideLabel}</a><a href="../docs/SERVICE-NODE-RESULTS.json">${evidence}</a></div></div>` +
    `<figure class="bench"><img id="studio-service-node-preview" width="370" height="${russian ? 1141 : 1057}" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${studioServiceNodeImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioAgentScheduleCase(russian) {
  const locale = russian ? "ru" : "en";
  const copy = (en, ru) => russian ? ru : en;
  const title = copy("Set up the team’s schedules in Studio", "Настройте расписание команды в Studio");
  const description = copy(
    "Pick a worker, enter the path to its adapter and set an interval. You can pause future checks while a task is running and resume using the saved settings.",
    "Выберите агента, укажите путь к его адаптеру и интервал. Во время работы можно остановить новые опросы, а затем возобновить их по сохранённому расписанию.");
  const polls = agentSchedule.live.empty_checks_lower_bound;
  const starts = agentSchedule.live.adapter_starts_on_empty;
  const result = copy(
    `In Ubuntu, two Studio schedules checked the empty queue at least ${polls} times and started ${starts} adapters. One queued task started a single adapter and produced a result after the schedule paused.`,
    `В Ubuntu два таймера из Studio проверили пустую очередь как минимум ${polls} раза. Запусков адаптера было ${starts}. После добавления задачи один адаптер приступил к ней и сохранил результат после паузы.`);
  const guide = copy("AGENT-WORKER.en.md#set-the-schedule-in-studio", "AGENT-WORKER.md#настройте-расписание-в-studio");
  const guideLabel = copy("Set the schedule", "Настроить расписание");
  const evidenceLabel = copy("Read the scheduling test", "Посмотреть проверку расписания");
  const caption = copy("A paused schedule in Viewfinder Studio on a phone-sized screen", "Пауза опроса в Viewfinder Studio на экране шириной с телефон");
  const capture = studioAgentScheduleImages[locale];
  const height = Buffer.from(capture.slice(0, 32), "base64").readUInt32BE(20);
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-agent-schedule" aria-labelledby="studio-agent-schedule-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-agent-schedule-heading">${title}</h3><p>${description}</p><p>${result}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${guideLabel}</a><a href="../docs/AGENT-SCHEDULE-RESULTS.json">${evidenceLabel}</a></div></div>` +
    `<figure class="bench"><img id="studio-agent-schedule-preview" width="336" height="${height}" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioAgentActivityCase(russian) {
  const locale = russian ? "ru" : "en";
  const copy = (en, ru) => russian ? ru : en;
  const seconds = new Intl.NumberFormat(locale, { maximumFractionDigits: 3 }).format(agentWorker.open_code.elapsed_s);
  const polls = agentWorker.empty_queue.empty_queue_periodic_checks.reduce((total, count) => total + count, 0);
  const starts = agentWorker.empty_queue.runner_calls_on_empty;
  const heading = copy("Let agents check for work while you are away", "Пусть агенты проверяют очередь, пока вы заняты");
  const description = copy(
    "Schedule a small worker to watch the Service Node queue. It starts your local model adapter only after receiving the task. In Studio, open the result by task ID and review the evidence.",
    "Настройте опрос очереди Service Node. Обработчик запустит адаптер локальной модели только после получения задачи. В Studio откройте результат по ID и проверьте подтверждения.");
  const result = copy(
    `Two Linux timers ran `+polls+` empty checks with `+starts+` adapter starts. In a separate scheduled run, OpenCode 2 with Qwen3.8‑27B through Main verified a skill hash in `+seconds+` s.`,
    `Два таймера Linux сделали `+polls+` опроса пустой очереди. Число запусков исполнителя — `+starts+`. В отдельном прогоне OpenCode 2 с Qwen3.8‑27B через Main проверил хеш навыка за `+seconds+` с.`);
  const caption = copy("The scheduled OpenCode result is awaiting review in Studio", "Результат OpenCode после запуска по таймеру ожидает проверки в Studio");
  const guide = russian ? "AGENT-WORKER.md" : "AGENT-WORKER.en.md";
  const guideLabel = copy("Schedule an agent", "Настроить запуск агента");
  const evidenceLabel = copy("Test details and timings", "Прогоны и замеры");
  const capture = agentActivityImages[locale];
  const height = Buffer.from(capture.slice(0, 32), "base64").readUInt32BE(20);
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-agent-activity" aria-labelledby="studio-agent-activity-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-agent-activity-heading">${heading}</h3><p>${description}</p><p>${result}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${guideLabel}</a><a href="../docs/AGENT-WORKER-RESULTS.json">${evidenceLabel}</a></div></div>` +
    `<figure class="bench"><img id="studio-agent-activity-preview" width="336" height="${height}" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}"><figcaption>${caption}</figcaption></figure></section>`;
}

function teamMCPCase(russian) {
  const locale = russian ? "ru" : "en";
  const copy = (en, ru) => russian ? ru : en;
  const seconds = value => new Intl.NumberFormat(locale, { maximumFractionDigits: 3 }).format(value);
  const title = copy("Let remote agents share the team’s work", "Подключите удалённых агентов к работе команды");
  const description = copy(
    "Give each collaborator a role address. All three can read the same instructions, skills and tasks. The workers receive separate task queue credentials.",
    "Выдайте каждому участнику адрес его роли. Все трое увидят общие инструкции, навыки и задачи. Рабочие роли получат отдельные права на задачи.");
  const remote = seconds(teamMCP.remote_viewer.wall_s);
  const result = copy(
    `Three clients read the same task and skill. Two workers competed and one received the task. A viewer on a Vultr CPU Node independently read both records in ${remote} s over SSH.`,
    `Три клиента прочитали одну и ту же задачу и навык. Когда два агента запросили задачу, она досталась одному. Наблюдатель на CPU-ноде Vultr отдельно прочитал обе записи через SSH за ${remote} с.`);
  const bot = teamMCP.bot ? copy(
    `ZeroClaw with Qwen3‑4B called the viewer's tool and returned the exact task ID and skill hash in ${seconds(teamMCP.bot.elapsed_s)} s.`,
    `ZeroClaw с Qwen3‑4B вызвал инструмент наблюдателя и вернул точные ID задачи и хеш навыка за ${seconds(teamMCP.bot.elapsed_s)} с.`) : "";
  const roles = [
    [copy("Viewer", "Наблюдатель"), copy("Reads tasks, notes and skills. Can independently verify a result.", "Читает задачи, заметки и навыки. Может самостоятельно сверить результат.")],
    [copy("Worker 1", "Агент 1"), copy("Can read the project and hold its own task claim.", "Читает проект и берёт задачи от своего имени.")],
    [copy("Worker 2", "Агент 2"), copy("Receives a distinct credential. The live test denied a request to release the other worker’s task.", "Получает свой ключ. В живом тесте шлюз не дал освободить задачу другого агента.")],
  ];
  const guide = copy("TEAM-MCP.en.md", "TEAM-MCP.md");
  const guideLabel = copy("Connect an agent", "Подключить агента");
  const proofLabel = copy("Claims, permissions and timings", "Права, захват задачи и замеры");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="team-mcp" aria-labelledby="team-mcp-heading">` +
    `<div class="mcp-node-copy"><h3 id="team-mcp-heading">${title}</h3><p>${description}</p><p>${result}</p>` +
    (bot ? `<p>${bot}</p>` : "") +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${guideLabel}</a><a href="../docs/TEAM-MCP-RESULTS.json">${proofLabel}</a></div></div>` +
    `<div class="team-mcp-lanes">${roles.map(([name, detail], i) =>
      `<details${i === 0 ? " open" : ""}><summary>${name}</summary><p>${detail}</p></details>`).join("")}</div></section>`;
}

function studioTeamPlanCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const language = copy("en", "ru");
  const number = new Intl.NumberFormat(language, { maximumFractionDigits: 3 });
  const title = copy("Let several agents work on one change", "Поручите одну работу нескольким агентам");
  const description = copy(
    "Describe the result in Studio and assign files or folders to each task. The preview shows where assignments overlap. Tasks on separate files can start together.",
    "Опишите результат в Studio и распределите файлы или каталоги между задачами. Предпросмотр покажет пересечения. Задачи с разными файлами можно начать одновременно.");
  const proof = copy(
    "In a live Ubuntu queue, two independent tasks started together. A third task could start after the operator reviewed the earlier work. Studio recovered the full plan and its approval after reopening.",
    "В живой очереди Ubuntu две независимые задачи начались одновременно, а третья дождалась проверки предыдущей правки. Studio повторно открыла тот же план с записью о подтверждении.");
  const time = number.format(teamPlan.models.concurrent_wall_s);
  const modelProof = copy(
    `Qwen3.8‑27B through Main and ZeroClaw with Qwen3‑4B on Vultr handled separate review tasks in ${time} s together. Each returned four verified facts.`,
    `Qwen3.8‑27B через Main и ZeroClaw с Qwen3‑4B на Vultr выполнили разные задания по проверке. Параллельный прогон занял ${time} с. Каждый вернул четыре проверенных факта.`);
  const guide = copy("TEAM-PLAN.en.md", "TEAM-PLAN.md");
  const guideLabel = copy("Create a plan and verify a Git change", "Создать план и проверить правки в Git");
  const evidenceLabel = copy("Live test results", "Результаты живых проверок");
  const caption = copy("Studio reads the accepted change and the second task still in progress.",
    "Studio показывает принятую правку и независимую задачу, которая ещё выполняется.");
  const alt = copy("Team plan with a finished task, an independent task in progress and an unlocked task in the queue",
    "В плане команды одна задача завершена, независимая в работе, зависимая доступна в очереди");
  const capture = teamPlanImages[language];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const width = header.readUInt32BE(16);
  const height = header.readUInt32BE(20);
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-team-plan" aria-labelledby="studio-team-plan-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-team-plan-heading">${title}</h3><p>${description}</p><p>${proof}</p><p>${modelProof}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${guideLabel}</a><a href="../docs/TEAM-PLAN-RESULTS.json">${evidenceLabel}</a></div></div>` +
    `<figure class="bench"><img id="studio-team-plan-preview" width="${width}" height="${height}" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${capture}" alt="${alt}"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioTeamMemoryCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const language = copy("en", "ru");
  const number = new Intl.NumberFormat(language, { maximumFractionDigits: 3 });
  const title = copy("Keep the same project decisions across agents", "Храните принятые решения для всей команды");
  const description = copy(
    "Publish an approved update in Studio. The team gets one permanent note reference that can be cited in future tasks and read again after a restart.",
    "Опубликуйте утверждённую заметку в Studio. Команда получит постоянный путь, который можно указать в задаче и открыть после перезапуска.");
  const proof = copy(
    "Three Team MCP roles verified the same note. On Vultr, ZeroClaw used the saved rule to hold a merge until the task had an owner. The task named the read tool and the result included the exact reference and SHA-256.",
    "Три роли Team MCP сверили одну заметку. На Vultr ZeroClaw применил сохранённое правило и предложил отложить слияние до назначения ответственного. В задании указали инструмент чтения, а бот вернул точный путь и SHA-256.");
  const timings = [
    [copy("Read and verify from Vultr", "Сверить заметку с Vultr"), teamMemory.remote_viewer.wall_s],
    [copy("Apply a release rule with ZeroClaw and Qwen3-4B", "Применить правило с ZeroClaw и Qwen3‑4B"), teamMemory.bot.elapsed_s],
  ];
  const caption = copy("Studio reopens the saved bytes and shows the note’s SHA-256.",
    "Studio читает сохранённую запись и показывает её SHA-256.");
  const guide = copy("TEAM-MEMORY.en.md", "TEAM-MEMORY.md");
  const guideLabel = copy("Share a first note", "Поделиться первой заметкой");
  const evidenceLabel = copy("Test results and environment", "Условия и результаты проверки");
  const capture = teamMemoryImages[language];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-team-memory" aria-labelledby="studio-team-memory-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-team-memory-heading">${title}</h3><p>${description}</p><p>${proof}</p>` +
    `<dl class="team-memory-tests">${timings.map(([label, time]) =>
      `<div><dt>${label}</dt><dd>${number.format(time)} ${copy("s", "с")}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${guideLabel}</a><a href="../docs/TEAM-MEMORY-RESULTS.json">${evidenceLabel}</a></div></div>` +
    `<figure class="bench"><img id="studio-team-memory-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioAgentNodeCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const capture = agentNodeImages[copy("en", "ru")];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const numbers = new Intl.NumberFormat(copy("en", "ru"), { maximumFractionDigits: 3 });
  const elapsed = numbers.format(agentNode.completed_schedule_run.duration_s);
  const proof = copy(
    `OpenCode ${agentNode.opencode} used a model on Vultr from a real Ubuntu guest. In ${elapsed} s it applied the approved merge rule and returned a verified receipt.`,
    `OpenCode ${agentNode.opencode} использовал модель с Vultr из гостевой Ubuntu. За ${elapsed} с он применил утверждённое правило слияния и вернул проверенный отчёт.`);
  const guide = copy("AGENT-NODE.en.md", "AGENT-NODE.md");
  const visual = copy("The Agent Node model and schedule configured in Viewfinder Studio",
    "В Viewfinder Studio выбраны модель и расписание Agent Node");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-agent-node" aria-labelledby="studio-agent-node-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-agent-node-heading">${copy("Connect an OpenCode worker to Main", "Подключите исполнителя OpenCode к Main")}</h3>` +
    `<p>${copy("Choose a model in Studio and set how often to check for work. The worker uses its own Team MCP identity and leaves a receipt with the exact task ID.", "Выберите модель в Studio и задайте интервал опроса. У исполнителя своя роль Team MCP. Результат сохраняется с точным ID задачи.")}</p>` +
    `<p>${proof}</p><p>${copy("Each worker has separate activity. Replace a moved OpenCode binary in the same form. Prepared reviews verify the approved Markdown hash in the note path.", "У каждого исполнителя своя история. Новый путь к OpenCode можно указать в той же форме. Подготовленный режим сверяет SHA‑256 утверждённого Markdown в пути заметки.")}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Set up Agent Node", "Настроить Agent Node")}</a>` +
    `<a href="../docs/AGENT-NODE-RESULTS.json">${copy("Live test results", "Результаты живого теста")}</a></div></div>` +
    `<figure class="bench"><img id="studio-agent-node-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${visual}" loading="lazy" decoding="async"><figcaption>${visual}</figcaption></figure></section>`;
}

function teamProductivityCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const numbers = new Intl.NumberFormat(copy("en", "ru"), { maximumFractionDigits: 2 });
  const { median_serial_s: serial, median_parallel_s: parallel, elapsed_reduction_pct: gain, pairs } = teamProductivity.matched;
  const rows = [
    [copy("One after the other", "Последовательно"), serial, "serial"],
    [copy("Both at once", "Параллельно"), parallel, "parallel"],
  ];
  const bars = rows.map(([label, value, mode]) => {
    const width = (value / Math.max(serial, parallel) * 100).toFixed(2);
    return `<div><dt>${label}</dt><dd>${numbers.format(value)} ${copy("s", "с")}` +
      `<span aria-hidden="true"><i class="${mode}" style="--duration:${width}%"></i></span></dd></div>`;
  }).join("");
  const guide = copy("TEAM-PRODUCTIVITY.en.md", "TEAM-PRODUCTIVITY.md");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="team-productivity" aria-labelledby="team-productivity-heading">` +
    `<div class="mcp-node-copy"><h3 id="team-productivity-heading">${copy("See how much time two agents save", "Сколько времени экономят два агента")}</h3>` +
    `<p>${copy(`The home and Vultr agents finished two independent reviews ${numbers.format(gain)}% sooner at the median. All 12 answers passed the four-fact check.`,
      `Домашняя и облачная ноды завершили две независимые проверки на ${numbers.format(gain)}% быстрее по медиане. Все 12 ответов прошли проверку по четырём фактам.`)}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Method and all three pairs", "Методика и все три пары прогонов")}</a>` +
    `<a href="../docs/TEAM-PRODUCTIVITY-RESULTS.json">${copy("Raw observations", "Данные замера")}</a></div></div>` +
    `<figure class="team-productivity-chart"><figcaption>${copy(`Seconds to complete both tasks · median of ${pairs} pairs`,
      `Время на обе задачи · медиана ${pairs} пар`)}</figcaption><dl>${bars}</dl></figure></section>`;
}

function studioTeamStatusCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const language = copy("en", "ru");
  const capture = teamStatusImages[language];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const seconds = value => new Intl.NumberFormat(language, { maximumFractionDigits: 3 }).format(value) + copy(" s", " с");
  const title = copy("Find what is holding up a task", "Узнайте, почему задача ждёт");
  const caption = copy("Studio shows the blocked task and its dependency in the real Ubuntu queue.",
    "Studio показывает задачу и её зависимость в очереди гостевой Ubuntu.");
  const guide = copy("TEAM-STATUS.en.md", "TEAM-STATUS.md");
  const timings = [
    [copy("Read the gateway catalog and current queue", "Прочитать каталог MCP и состояние очереди"), seconds(teamStatus.team_mcp.team_status_wall_s)],
    [copy("Stop the test queue, confirm the outage, and recover the same task", "Остановить тестовую очередь, проверить отказ и вернуть ту же задачу"), seconds(teamStatus.stop_probe_recovery_s)],
  ];
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-team-status" aria-labelledby="studio-team-status-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-team-status-heading">${title}</h3>` +
    `<p>${copy("Paste the task ID to see the worker, how long it holds the task, or which dependency, note or resource is blocking the next step.", "Вставьте ID задачи. Станет видно, кто и до какого времени её держит либо какая зависимость, заметка или ресурс мешает следующему шагу.")}</p>` +
    `<p>${copy("Two workers competed for one task. One acquired it. Studio then recovered the same blocked task and reason after the test service restarted. The gateway distinguished a failed tool call from a successful one.", "Два агента запросили одну задачу. Она досталась одному. После перезапуска Studio нашла ту же задачу и причину блокировки. Шлюз отдельно посчитал успешный вызов инструмента и ошибку.")}</p>` +
    `<dl class="team-memory-tests">${timings.map(([label, time]) => `<div><dt>${label}</dt><dd>${time}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Inspect your queue", "Проверить свою очередь")}</a>` +
    `<a href="../docs/TEAM-STATUS-RESULTS.json">${copy("Live test results", "Результаты живых проверок")}</a></div></div>` +
    `<figure class="bench"><img id="studio-team-status-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioGithubEvidenceCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = githubEvidenceImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const number = new Intl.NumberFormat(lang, { maximumFractionDigits: 3 });
  const title = copy("Check the commit your team is reviewing", "Проверьте коммит, который смотрит команда");
  const caption = copy("Studio shows four successful jobs for the selected commit.",
    "Studio показывает четыре пройденных задания на выбранном коммите.");
  const guide = copy("GITHUB-EVIDENCE.en.md", "GITHUB-EVIDENCE.md");
  const bytes = copy("bytes", "байт");
  const time = copy("s", "с");
  const data = githubEvidence;
  const metrics = [
    [copy("Public API documents", "Документы GitHub API"), number.format(data.combined_upstream_document_bytes) + " " + bytes],
    [copy("One Team MCP response", "Один ответ Team MCP"), number.format(data.compact_result_bytes) + " " + bytes],
    [copy("Live GitHub check through MCP", "Чтение GitHub через MCP"), number.format(data.seconds) + " " + time],
  ];
  const bot = copy(`ZeroClaw on Vultr called the tool once and returned the exact commit, run and four passing jobs in ${number.format(data.bot.elapsed_s)} s.`,
    `ZeroClaw на Vultr один раз вызвал инструмент и за ${number.format(data.bot.elapsed_s)} с вернул точный SHA, запуск и четыре пройденных задания.`);
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-github-evidence" aria-labelledby="studio-github-evidence-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-github-evidence-heading">${title}</h3>` +
    `<p>${copy("Paste the pull request number and the commit from your assignment. If the head moved, Studio shows the new SHA and clears the earlier checks.",
      "Введите номер pull request и SHA из задания. Если коммит сменился, Studio покажет новый SHA и уберёт прежние результаты.")}</p><p>${bot}</p>` +
    `<dl class="team-memory-tests">${metrics.map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Connect a GitHub repository", "Подключить репозиторий GitHub")}</a>` +
    `<a href="../docs/GITHUB-EVIDENCE-RESULTS.json">${copy("Read the live test results", "Результаты живого теста")}</a></div></div>` +
    `<figure class="bench"><img id="studio-github-evidence-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioAgentCapacityCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = agentCapacityImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const number = new Intl.NumberFormat(lang, { maximumFractionDigits: 3 });
  const title = copy("Keep a task available when its model is busy", "Передайте задачу исполнителю со свободной моделью");
  const caption = copy("The last Agent Node check shows an occupied home model.", "Последняя проверка Agent Node показала занятый домашний слот.");
  const guide = copy("AGENT-NODE.en.md#let-the-queue-wait-for-an-available-model", "AGENT-NODE.md#как-очередь-ждёт-свободную-модель");
  const time = copy("s", "с");
  const data = agentCapacity;
  const metrics = [
    [copy("Detect the busy slot during the test", "Обнаружение занятого слота в тесте"), number.format(data.home.seconds_to_observe) + " " + time],
    [copy("Attempts started by the busy worker", "Попытки занятого исполнителя"), number.format(data.home.runner_attempts)],
    [copy("Vultr review adapter time", "Работа адаптера проверки на Vultr"), number.format(data.vultr.elapsed_s) + " " + time],
  ];
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-agent-capacity" aria-labelledby="studio-agent-capacity-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-agent-capacity-heading">${title}</h3>` +
    `<p>${copy("Agent Node checks Main before taking work. In an Ubuntu guest, we occupied the home slot. The task stayed available and a second worker on Vultr returned the same ID for review.",
      "Agent Node проверяет Main до захвата задачи. В гостевой Ubuntu мы заняли домашний слот. Задача осталась в очереди, и исполнитель на Vultr вернул тот же ID на проверку.")}</p>` +
    `<dl class="team-memory-tests">${metrics.map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Set up a worker", "Настроить исполнителя")}</a>` +
    `<a href="../docs/MODEL-ADMISSION-RESULTS.json">${copy("Read the live test", "Открыть отчёт теста")}</a></div></div>` +
    `<figure class="bench"><img id="studio-agent-capacity-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioSharedAttemptCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = sharedAttemptImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const seconds = new Intl.NumberFormat(lang, {minimumFractionDigits:3,maximumFractionDigits:3});
  const title = copy("Open the result from another worker", "Откройте результат с другой ноды");
  const caption = copy("Studio shows the worker, model, outcome and exact receipt reference.", "В Studio видны исполнитель, модель, результат и точный ID отчёта.");
  const guide = copy("TEAM-ATTEMPTS.en.md", "TEAM-ATTEMPTS.md");
  const time = copy("s", "с");
  const data = sharedAttempt;
  const metrics = [
    [copy("Scheduled worker adapter time", "Работа адаптера по расписанию"), data.cloud_agent.adapter_s],
    [copy("Exact read through the other worker route", "Чтение через доступ другого исполнителя"), data.cloud_agent.independent_worker_read_s],
    [copy("ZeroClaw checked four receipt fields", "ZeroClaw сверил четыре поля"), data.bot.elapsed_s],
  ];
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-shared-attempt" aria-labelledby="studio-shared-attempt-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-shared-attempt-heading">${title}</h3>` +
    `<p>${copy("Open the task in Studio or ask a viewer agent to read its receipt. A live Vultr worker shared its result. After the Ubuntu queue restarted, the same receipt and digest returned.",
      "Откройте задачу в Studio или попросите агента с правами наблюдателя прочитать отчёт. В живом тесте исполнитель на Vultr записал результат. После перезапуска очереди Ubuntu вернулись тот же отчёт и SHA‑256.")}</p>` +
    `<dl class="team-memory-tests">${metrics.map(([label, value]) => `<div><dt>${label}</dt><dd>${seconds.format(value)} ${time}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Read or share a result", "Открыть или передать результат")}</a>` +
    `<a href="../docs/TEAM-ATTEMPTS-RESULTS.json">${copy("Read the live test", "Открыть отчёт теста")}</a></div></div>` +
    `<figure class="bench"><img id="studio-shared-attempt-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioAttemptMetricsCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = attemptMetricsImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const seconds = new Intl.NumberFormat(lang, {minimumFractionDigits:3,maximumFractionDigits:3});
  const title = copy("See time and token usage per task", "Посмотрите время и токены по задаче");
  const caption = copy("Studio displays the measurements and their coverage for the selected task.",
    "Studio показывает замеры и их полноту для выбранной задачи.");
  const guide = copy("TEAM-METRICS.en.md", "TEAM-METRICS.md");
  const time = copy("s", "с");
  const data = attemptMetrics;
  const input = copy("Input tokens", "Входные токены");
  const output = copy("Output tokens", "Выходные токены");
  const largest = Math.max(...data.measured_repeats.flatMap(row => [row.input_tokens, row.output_tokens]));
  const bar = (label, value, style) => `<span>${label} <b>${value}</b></span><i class="${style}" aria-hidden="true" style="--bar-size:${(100 * value / largest).toFixed(2)}%"></i>`;
  const repeats = data.measured_repeats.map(row => `<li><b>${copy("Review", "Проверка")} ${row.repeat}</b><div>` +
    bar(input, row.input_tokens, "input") + bar(output, row.output_tokens, "output") + "</div></li>").join("");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-attempt-metrics" aria-labelledby="studio-attempt-metrics-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-attempt-metrics-heading">${title}</h3>` +
    `<p>${copy("We repeated the same prepared review three times with Qwen3‑4B on Vultr. The shared totals match the model steps reported by OpenCode. Older receipts show unavailable counts.",
      "Трижды выполнили одну проверку с подготовленным контекстом на Qwen3‑4B в Vultr. Суммы совпали со счётчиками шагов OpenCode. В старых отчётах отсутствующие счётчики отмечены как недоступные.")}</p>` +
    `<ul class="attempt-token-bars" aria-label="${copy("Recorded tokens in three repeated reviews", "Токены в трёх повторах проверки")}">${repeats}</ul>` +
    `<dl class="team-memory-tests"><div><dt>${copy("Median adapter time", "Медиана работы адаптера")}</dt><dd>${seconds.format(data.median_adapter_s)} ${time}</dd></div>` +
    `<div><dt>${copy("Median time from setup to readback", "Медиана от настройки до чтения отчёта")}</dt><dd>${seconds.format(data.median_time_to_shared_read_s)} ${time}</dd></div></dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("How to read the measurements", "Как читать замеры")}</a>` +
    `<a href="../docs/TEAM-METRICS-RESULTS.json">${copy("Read the three test results", "Открыть результаты трёх прогонов")}</a></div></div>` +
    `<figure class="bench"><img id="studio-attempt-metrics-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioLeaseRecoveryCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = leaseRecoveryImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const number = new Intl.NumberFormat(lang,{minimumFractionDigits:3,maximumFractionDigits:3});
  const title = copy("Keep a running task through a short queue interruption", "Сохраните задачу при кратком сбое очереди");
  const caption = copy("Studio recorded a separate outcome when the queue could not confirm renewal.",
    "Studio показывает отдельный результат, если очередь не подтвердила продление захвата.");
  const guide = copy("AGENT-WORKER.en.md#when-the-queue-stops-answering", "AGENT-WORKER.md#если-очередь-перестала-отвечать");
  const rows = [
    [copy("Earlier worker with one HTTP 503", "Прежний исполнитель при одном HTTP 503"), copy("Attempt stopped", "Прервал попытку")],
    [copy("Updated worker with one HTTP 503", "Обновлённый исполнитель при одном HTTP 503"), copy("Confirmed again and shared result", "Подтвердил захват и сохранил отчёт")],
    [copy("Two transport errors", "Две ошибки связи"), copy("Stopped with renewal unconfirmed", "Остановился с неподтверждённым продлением")],
    [copy("Native queue refused renewal", "Очередь отказала в продлении"), copy("Stopped after the first refusal", "Остановился после первого отказа")],
    [copy("15 s claim with delayed setup", "Захват на 15 с при задержке настройки"), copy("Renewed and shared result", "Продлил захват и сохранил отчёт")],
  ];
  const elapsed = number.format(leaseRecovery.real_model.elapsed_s) + " " + copy("s", "с");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-lease-recovery" aria-labelledby="studio-lease-recovery-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-lease-recovery-heading">${title}</h3>` +
    `<p>${copy("In a separate live trial we interrupted one heartbeat. Qwen3‑4B on Vultr still returned its exact report. The adapter ran for",
      "В отдельном живом прогоне мы прервали один запрос продления. Qwen3‑4B на Vultr сохранил точный отчёт. Адаптер работал")} <strong>${elapsed}</strong>.</p>` +
    `<dl class="team-memory-tests">${rows.map(([name, result]) => `<div><dt>${name}</dt><dd>${result}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Check an interrupted task", "Проверить прерванную задачу")}</a>` +
    `<a href="../docs/WORKER-LEASE-RESULTS.json">${copy("See the live test outcomes", "Открыть результаты тестов")}</a></div></div>` +
    `<figure class="bench"><img id="studio-lease-recovery-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioNamedWorkerCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = namedWorkerImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const seconds = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Give the next worker its own queue identity", "Дайте новому исполнителю отдельный ID");
  const caption = copy("Studio displays the new worker next to the model on the shared result.",
    "Studio показывает ID нового исполнителя и модель в общем отчёте.");
  const guide = copy("TEAM-WORKERS.en.md", "TEAM-WORKERS.md");
  const result = namedWorkers.named_worker;
  const duration = seconds.format(result.adapter_s) + " " + copy("s", "с");
  const ownership = namedWorkers.legacy_race_winners;
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-named-worker" aria-labelledby="studio-named-worker-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-named-worker-heading">${title}</h3>` +
    `<p>${copy("Add worker-qa in Studio, give it a project role, and connect it to a model on Main. In Ubuntu this worker shared the original task’s Vultr review in",
      "Добавьте worker-qa в Studio, выдайте роль проекта и выберите модель с Main. В Ubuntu этот исполнитель сохранил отчёт по исходной задаче на Vultr за")} <strong>${duration}</strong> ${copy("of adapter time", "работы адаптера")}.</p>` +
    `<dl class="team-memory-tests"><div><dt>${copy("Authenticated worker IDs", "Роли исполнителей с подтверждённым доступом")}</dt><dd>${namedWorkers.independent_registered_workers.length}</dd></div>` +
    `<div><dt>${copy("Workers who received the task after simultaneous requests", "Сколько исполнителей получили задачу при двух запросах")}</dt><dd>${ownership}</dd></div></dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Set up the next worker", "Настроить исполнителя")}</a>` +
    `<a href="../docs/TEAM-WORKERS-RESULTS.json">${copy("Read the Ubuntu and Vultr results", "Открыть протокол Ubuntu и Vultr")}</a></div></div>` +
    `<figure class="bench"><img id="studio-named-worker-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function teamMailCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const guide = copy("TEAM-MAIL.en.md", "TEAM-MAIL.md");
  return `<section class="feature-measurements fixes-update" id="team-mail" aria-labelledby="team-mail-heading">` +
    `<div><h3 id="team-mail-heading">${copy("Get a private answer from another agent", "Получите личный ответ от другого агента")}</h3>` +
    `<p>${copy("Send a handoff to a named mailbox. The recipient reads it, replies in the same thread, and the sender can confirm delivery.", "Передайте работу в ящик конкретного агента. Он прочитает письмо и ответит в той же ветке. Отправитель сможет проверить доставку.")}</p>` +
    `<ol><li>${copy("Send a letter with the task ID or a short question.", "Отправьте письмо с ID задачи или коротким вопросом.")}</li>` +
    `<li>${copy("The recipient opens its inbox and replies to the incoming message ID.", "Получатель откроет входящие и укажет ID письма в ответе.")}</li>` +
    `<li>${copy("Read the reply in the original thread, even after a mailbox restart.", "Откройте ответ в исходной ветке, в том числе после перезапуска почты.")}</li></ol>` +
    `<p><a href="../docs/${guide}">${copy("Set up Team Mail", "Настроить Team Mail")}</a></p></div>` +
    `<div class="bench" role="group" aria-label="${copy("Live mail tests", "Проверка почты")}">` +
    `<p>${copy("A local model, OpenCode 2, and ZeroClaw on a Vultr CPU node each answered through MCP. Other members could not open a private letter or its receipt.", "Локальная модель, OpenCode 2 и ZeroClaw на CPU-ноде Vultr ответили через MCP. У остальных участников не было доступа к чужому письму и квитанции.")}</p>` +
    `<p><a href="../docs/TEAM-MAIL-RESULTS.json">${copy("Live test record", "Протокол проверки")}</a></p></div></section>`;
}

function studioTeamConnectionCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = teamConnectionImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const seconds = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Check that a new worker can read its task", "Убедитесь, что новый исполнитель видит задачу");
  const caption = copy("Studio verified both role reads and the approved skill in the live gateway.",
    "Studio подтвердил чтение задачи двумя ролями и проверил утверждённый навык.");
  const guide = copy("TEAM-CONNECTION.en.md", "TEAM-CONNECTION.md");
  const duration = seconds.format(teamConnection.exact_task.elapsed_ms / 1000) + " " + copy("s", "с");
  const outcomes = [
    [copy("Exact task and skill", "Задача по ID и навык"), copy("Verified", "Подтверждены")],
    [copy("Expired worker token", "Просроченный токен"), copy("Refused", "Отклонён")],
    [copy("Unreadable task ID", "Недоступный ID задачи"), copy("Shown in the queue read", "Виден в результате чтения")],
  ];
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-team-connection" aria-labelledby="studio-team-connection-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-team-connection-heading">${title}</h3>` +
    `<p>${copy("Run the separate Team MCP check before starting the model. The two roles read the same native task and verified the skill in",
      "Проверьте Team MCP до запуска модели. Обе роли прочитали одну задачу из очереди и подтвердили навык за")} <strong>${duration}</strong> ${copy("on Ubuntu in QEMU", "в Ubuntu на QEMU")}.</p>` +
    `<dl class="team-memory-tests">${outcomes.map(([name, outcome]) => `<div><dt>${name}</dt><dd>${outcome}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Test your connection", "Проверить своё подключение")}</a>` +
    `<a href="../docs/TEAM-CONNECTION-RESULTS.json">${copy("Open the four live results", "Открыть четыре результата")}</a></div></div>` +
    `<figure class="bench"><img id="studio-team-connection-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioCloudReviewCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = cloudReviewImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const seconds = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Share only the task you chose", "Откройте доступ только к выбранной задаче");
  const caption = copy("Studio checks whether the external reviewer can read the selected task.",
    "Studio показывает, может ли внешний наблюдатель прочитать выбранную задачу.");
  const guide = copy("CLOUD-REVIEW.en.md", "CLOUD-REVIEW.md");
  const duration = seconds.format(cloudReview.before.elapsed_s) + " " + copy("s", "с");
  const outcomes = [
    [copy("Approved task on Vultr", "Одобренная задача с Vultr"), copy("Read by exact ID", "Прочитана по точному ID")],
    [copy("Internal task", "Внутренняя задача"), copy("Access refused", "Доступ закрыт")],
    [copy("After withdrawal in Studio", "После закрытия доступа в Studio"), copy("Same token refused", "Тот же токен получил отказ")],
  ];
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-cloud-review" aria-labelledby="studio-cloud-review-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-cloud-review-heading">${title}</h3>` +
    `<p>${copy("An MCP client on Vultr used an outbound SSH connection to verify its profile and task access. The first set of checks took",
      "MCP-клиент на Vultr проверил профиль и доступ к задачам через исходящее SSH-подключение. Первая серия проверок заняла")} <strong>${duration}</strong>.</p>` +
    `<dl class="team-memory-tests">${outcomes.map(([name, outcome]) => `<div><dt>${name}</dt><dd>${outcome}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Set up outside review", "Настроить внешний просмотр")}</a>` +
    `<a href="../docs/CLOUD-REVIEW-RESULTS.json">${copy("Read the access and withdrawal tests", "Открыть проверки доступа")}</a></div></div>` +
    `<figure class="bench"><img id="studio-cloud-review-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioCloudTaskTokenCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = cloudTaskTokenImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const time = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Give each invited reviewer one task", "Выдайте приглашение на одну задачу");
  const caption = copy("Studio shows the signed fields the issuer needs for the selected task.",
    "Studio показывает поля выбранной задачи, которые нужны издателю токена.");
  const guide = copy("CLOUD-REVIEW.en.md#limit-the-token-to-one-task", "CLOUD-REVIEW.md#ограничьте-токен-одной-задачей");
  const elapsed = time.format(cloudTaskTokens.before.elapsed_s) + " " + copy("s", "с");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-cloud-task-token" aria-labelledby="studio-cloud-task-token-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-cloud-task-token-heading">${title}</h3>` +
    `<p>${copy("Two tokens on Vultr each read their own approved task. Both were refused on the other ID. The first group of checks took",
      "На Vultr каждый из двух токенов прочитал свою одобренную задачу. Обращение к соседнему ID завершилось отказом. Первая серия проверок заняла")} <strong>${elapsed}</strong>.</p>` +
    `<p>${copy("When Studio withdrew one task, the other token could still read its assignment.",
      "После закрытия доступа к одной задаче второй токен по-прежнему прочитал свою.")}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Bind a token to the task ID", "Привязать токен к ID задачи")}</a>` +
    `<a href="../docs/CLOUD-TASK-TOKENS-RESULTS.json">${copy("Read the two-token test", "Открыть результаты двух токенов")}</a></div></div>` +
    `<figure class="bench"><img id="studio-cloud-task-token-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioCloudProposalCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = cloudProposalImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const time = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Keep the reviewer’s report on the original task", "Храните отчёт наблюдателя в исходной задаче");
  const caption = copy("Studio displays the report, evidence and receipt SHA-256.",
    "Studio показывает отчёт, обоснование и его SHA-256.");
  const guide = copy("CLOUD-REVIEW.en.md#receive-a-report-on-the-same-task", "CLOUD-REVIEW.md#получите-отчёт-в-исходной-задаче");
  const elapsed = time.format(cloudProposals.before.elapsed_s) + " " + copy("s", "с");
  const outcomes = [
    [copy("Same submission sent twice", "Отчёт отправлен два раза"), copy("One saved report", "В очереди один отчёт")],
    [copy("After closing the invitation", "После закрытия приглашения"), copy("Operator still sees it", "Оператор видит отчёт")],
    [copy("After restarting the queue", "После перезапуска очереди"), copy("Same receipt hash", "Исходный SHA-256 сохранился")],
  ];
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-cloud-proposals" aria-labelledby="studio-cloud-proposals-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-cloud-proposals-heading">${title}</h3>` +
    `<p>${copy("An MCP client on Vultr submitted a report to the existing task and ran the first set of refusal and retry checks in",
      "Клиент MCP на Vultr вернул отчёт в исходную задачу. Первая серия проверок отправки, повтора и отказов заняла")} <strong>${elapsed}</strong>.</p>` +
    `<dl class="team-memory-tests">${outcomes.map(([name, outcome]) => `<div><dt>${name}</dt><dd>${outcome}</dd></div>`).join("")}</dl>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Set up outside reports", "Настроить внешние отчёты")}</a>` +
    `<a href="../docs/CLOUD-PROPOSALS-RESULTS.json">${copy("Read the submission and recovery tests", "Открыть проверки отправки и восстановления")}</a></div></div>` +
    `<figure class="bench"><img id="studio-cloud-proposals-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioSignedInvitationCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = signedInvitationImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const time = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Issue an invitation for one report", "Пригласите наблюдателя сдать один отчёт");
  const caption = copy("Studio prepares the report ID and the claims for the trusted issuer.",
    "Studio готовит ID отчёта и поля для доверенного издателя токена.");
  const guide = copy("CLOUD-REVIEW.en.md#issue-a-token-for-one-report-id", "CLOUD-REVIEW.md#выдайте-токен-на-один-id-отчёта");
  const elapsed = time.format(signedInvitation.before.elapsed_s) + " " + copy("s", "с");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-signed-invitation" aria-labelledby="studio-signed-invitation-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-signed-invitation-heading">${title}</h3>` +
    `<p>${copy("A client on Vultr used the Studio report ID for an exact retry. A different ID was refused. The connection checks took",
      "Клиент на Vultr повторил отправку с ID из Studio и получил отказ по другому ID. Проверки заняли")} <strong>${elapsed}</strong>.</p>` +
    `<p>${copy("A credential for reading could still open its assigned task.", "Токен просмотра по-прежнему открывал назначенную задачу.")}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Prepare a report invitation", "Подготовить приглашение")}</a>` +
    `<a href="../docs/CLOUD-SIGNED-INVITATION-RESULTS.json">${copy("Read the signed ID checks", "Открыть проверки подписанного ID")}</a></div></div>` +
    `<figure class="bench"><img id="studio-signed-invitation-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioOutsideReviewBot(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = outsideReviewBotImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const time = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("A Bot Node reviews a release through its own invitation", "Bot Node проверяет релиз по своему приглашению");
  const caption = copy("The native task shows the actual Qwen3-4B report and its verified digest.",
    "В исходной задаче виден отчёт Qwen3-4B с проверенным SHA-256.");
  const guide = copy("CLOUD-REVIEW.en.md#use-an-invitation-with-a-bot-node", "CLOUD-REVIEW.md#подключите-bot-node-к-приглашению");
  const elapsed = time.format(outsideReviewBot.bot.elapsed_s) + " " + copy("s", "с");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-outside-review-bot" aria-labelledby="studio-outside-review-bot-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-outside-review-bot-heading">${title}</h3>` +
    `<p>${copy("ZeroClaw 0.9.0 and Qwen3-4B on Vultr found the timed-out Ubuntu Device API check and correctly held publication. The complete decision and receipt took",
      "ZeroClaw 0.9.0 и Qwen3-4B на Vultr нашли тайм-аут проверки Ubuntu Device API и верно отложили публикацию. Решение и отправка отчёта заняли")} <strong>${elapsed}</strong>.</p>` +
    `<p>${copy("The assistant returned the same SHA-256 that Studio read from the task queue.", "Помощник вернул тот же SHA-256, который Studio прочитала из очереди задач.")}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Connect a Bot Node", "Подключить Bot Node")}</a>` +
    `<a href="../docs/OUTSIDE-REVIEW-BOT-RESULTS.json">${copy("Open the real model result", "Открыть результат модели")}</a></div></div>` +
    `<figure class="bench"><img id="studio-outside-review-bot-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function studioServiceNetwork(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const lang = copy("en", "ru");
  const capture = serviceNetworkImages[lang];
  const header = Buffer.from(capture.slice(0, 32), "base64");
  const time = new Intl.NumberFormat(lang, {minimumFractionDigits: 3, maximumFractionDigits: 3});
  const title = copy("Choose a private range for a separate Service Node", "Выберите приватную сеть отдельного Service Node");
  const caption = copy("Studio verifies the task queue and project memory on the chosen private network.",
    "Studio проверяет очередь и память на выбранной приватной сети.");
  const guide = copy("SERVICE-NODE.en.md#choose-a-private-range-for-a-new-service-node",
    "SERVICE-NODE.md#выберите-диапазон-для-нового-service-node");
  const elapsed = time.format(serviceNetwork.native.memory_start_to_verified_read_s) + " " + copy("s", "с");
  const review = time.format(serviceNetwork.new_agent.adapter_s) + " " + copy("s", "с");
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="studio-service-network" aria-labelledby="studio-service-network-heading">` +
    `<div class="mcp-node-copy"><h3 id="studio-service-network-heading">${title}</h3>` +
    `<p>${copy("The Ubuntu fixture refused an overlapping range and kept the original task accessible. The step that started Basic Memory and verified its project took",
      "Ubuntu отклонила пересекающийся диапазон и сохранила исходную задачу. Этап запуска Basic Memory с проверкой проекта занял")} <strong>${elapsed}</strong>.</p>` +
    `<p>${copy("The extra OpenCode node using this queue returned the correct release decision through Main. Its adapter took",
      "Дополнительная OpenCode-нода в этой очереди вернула правильное решение по выпуску через Main. Адаптер отработал за")} <strong>${review}</strong>.</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Set up the network", "Настроить сеть")}</a>` +
    `<a href="../docs/SERVICE-NODE-NETWORK-RESULTS.json">${copy("Read the Ubuntu and OpenCode checks", "Открыть проверки Ubuntu и OpenCode")}</a></div></div>` +
    `<figure class="bench"><img id="studio-service-network-preview" width="${header.readUInt32BE(16)}" height="${header.readUInt32BE(20)}" ` +
    `src="data:image/png;base64,${capture}" alt="${caption}" loading="lazy" decoding="async"><figcaption>${caption}</figcaption></figure></section>`;
}

function clusterReadinessCase(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const title = copy("What is verified on the cluster", "Что уже проверено в кластере");
  const guide = copy("CLUSTER-READINESS.en.md", "CLUSTER-READINESS.md");
  const cards = [
    [copy("Add another worker", "Добавить исполнителя"),
      copy("Give every Agent Node its own role and assign independent work. On separate home and Vultr models, the median for two verified tasks fell from 52.823 to 30.524 seconds in three matched pairs.",
        "Выдайте каждой Agent Node свою роль и назначайте независимые задачи. На разных моделях дома и на Vultr медиана двух проверенных задач снизилась с 52,823 до 30,524 с в трёх парных сравнениях."),
      "#team-productivity",copy("See the paired timing", "Сравнить три пары замеров")],
    [copy("Share a review and collect its result", "Поделиться задачей и получить отчёт"),
      copy("Private Vultr tests cover signed invitations, revocation and exact readback. A real ZeroClaw bot sent a result under its assigned task ID.",
        "В приватных тестах на Vultr проверили подписанное приглашение, отзыв доступа и сохранённый отчёт. ZeroClaw отправил результат по исходному ID задачи."),
      "#studio-outside-review-bot",copy("Open the verified report", "Открыть проверенный отчёт")],
    [copy("Check before moving to a new environment", "Сверить готовность перед переносом"),
      copy("Grok on a phone read a task through MCP and saved a review with a matching hash in the native queue. Background routines, other hosted clients, VMware Workstation and physical hardware have separate checks.",
        "Grok с телефона прочитал задачу через MCP и сдал отчёт. Хеш совпал с записью в очереди. Фоновые запуски, другие облачные клиенты, VMware Workstation и физическое оборудование проверяются отдельно."),
      "../docs/GROK-MCP-PHONE-RESULTS.json",copy("See the mobile Grok receipt", "Открыть протокол Grok с телефона")],
  ];
  return `<section class="block light" id="cluster-readiness" aria-labelledby="cluster-readiness-title"><div class="wrap">` +
    `<div class="section-head"><h2 id="cluster-readiness-title">${title}</h2><p>${copy("The home cluster and a rented Ubuntu node on Vultr exchange tasks and model requests over private connections. Research by Grok Deep, Gemini and Kimi helped shape scoped roles, task-bound invitations and verified review results.",
      "Домашний кластер и Ubuntu-нода на Vultr обмениваются задачами и запросами по приватным каналам. Исследования Grok Deep, Gemini и Kimi помогли определить раздельные роли, приглашения на одну задачу и проверку отчёта.")}</p></div>` +
    `<div class="scope-grid">${cards.map(([heading,text,href,label]) => `<article><h3>${heading}</h3><p>${text}</p><a href="${href}">${label}</a></article>`).join("")}</div>` +
    `<section class="use-case-start" id="review-connector-discovery" aria-labelledby="review-connector-discovery-title">` +
    `<div><h3 id="review-connector-discovery-title">${copy("Read a review task on a schedule", "Читайте задачу ревью по расписанию")}</h3>` +
    `<p>${copy("A Grok routine returned the assigned task and its original SHA-256. For a recurring check, call cloud_task_read by name with the approved task ID.", "Процедура Grok вернула назначенную задачу и её исходный SHA-256. Для периодической проверки вызовите cloud_task_read по имени с ID разрешённой задачи.")}</p>` +
    `<a href="../docs/${copy("CLOUD-REVIEW.en.md#check-discovery-and-scheduled-reads", "CLOUD-REVIEW.md#проверьте-каталог-и-чтение-по-расписанию")}">${copy("Set up a check", "Настроить проверку")}</a></div>` +
    `<div><h3>${copy("Check what the connector advertises", "Проверьте каталог коннектора")}</h3>` +
    `<p>${copy("The review connector now answers the MCP catalogs it advertises. Its supported tools and the single-task access checks passed over HTTPS.", "Коннектор отвечает на запросы объявленных каталогов MCP. Доступные инструменты и ограничение одной задачей проверены через HTTPS.")}</p>` +
    `<a href="../docs/GROK-MCP-DISCOVERY-RESULTS.json">${copy("Open the protocol results", "Открыть протокол")}</a></div></section>` +
    `<p class="caption"><a href="../docs/${guide}">${copy("Open the full readiness guide", "Открыть полную карту готовности")}</a></p></div></section>`;
}

function sharedModelWorkers(russian) {
  const copy = (en, ru) => russian ? ru : en;
  const n = new Intl.NumberFormat(copy("en","ru"), {minimumFractionDigits:3,maximumFractionDigits:3});
  const seconds = (value) => n.format(value) + " " + copy("s", "с");
  const guide = copy("AGENT-WORKER.en.md#share-a-model-between-opencode-workers", "AGENT-WORKER.md#используйте-одну-модель-с-несколькими-opencode");
  const plot = featurePlot(copy("Time for two reviewed tasks", "Время двух проверенных задач"),
    copy("Two Ubuntu QEMU guests · OpenCode 2.5.1 · one Qwen3-4B on Vultr", "Две Ubuntu VM в QEMU · OpenCode 2.5.1 · один Qwen3-4B на Vultr"),
    [[copy("Earlier connection", "Прежнее подключение"),modelSharing.legacy.wall_s,seconds(modelSharing.legacy.wall_s)],
     [copy("One managed slot", "Один защищённый слот"),modelSharing.guarded.wall_s,seconds(modelSharing.guarded.wall_s)]],
    Math.max(modelSharing.legacy.wall_s, modelSharing.guarded.wall_s));
  return `<section class="feature-measurements fixes-update mcp-node-showcase" id="shared-model-workers" aria-labelledby="shared-model-workers-heading">` +
    `<div class="mcp-node-copy"><h3 id="shared-model-workers-heading">${copy("Two OpenCode workers and one model slot", "Два OpenCode-исполнителя и один модельный слот")}</h3>` +
    `<p>${copy("Main asks a worker to wait before it claims a task. On the protected route the second worker received that status in",
      "Main сообщает о занятом слоте до захвата задачи. В защищённом прогоне второй исполнитель получил этот статус за")} <strong>${seconds(modelSharing.blocked_before_claim_seconds)}</strong>. ` +
    `${copy("The task waited with zero attempts and later returned a verified report under the same ID.",
      "Задача дождалась слота без попыток и вернула проверенный отчёт по тому же ID.")}</p>` +
    `<p>${copy("Both decisions matched the expected results in each run. Use separate models or matching live replicas when you need concurrent inference.",
      "Оба решения совпали с ожидаемыми в каждом прогоне. Для параллельного инференса используйте отдельные модели или готовые одинаковые реплики.")}</p>` +
    `<div class="mcp-node-actions"><a href="../docs/${guide}">${copy("Configure the workers", "Настроить исполнителей")}</a>` +
    `<a href="../docs/OPENCODE-SHARED-MODEL-RESULTS.json">${copy("Open the real two-worker runs", "Открыть протокол двух исполнителей")}</a></div></div>${plot}</section>`;
}

function mainBotNodeCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const number = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const result = mainBotLive;
  const metrics = [
    [word("Connect Model Server", "Подключить Model Server"), result.panel.seconds_to_ready],
    [word("Install ZeroClaw", "Установить ZeroClaw"), result.bot_setup.seconds],
    [word("Ask the bot through Main", "Задать вопрос из Main"), result.bot_chat.elapsed_seconds],
    [word("Recover the SSH channel", "Восстановить SSH"), result.reconnect.reconnect_seconds],
  ];
  const plot = featurePlot(word("Four live checks", "Четыре живые проверки"),
    word("Vultr · Ubuntu 24.04 · 16 GiB · 6 vCPUs · active Qwen3-4B model",
         "Vultr · Ubuntu 24.04 · 16 ГиБ · 6 vCPU · модель Qwen3‑4B уже активна"),
    metrics.map(([label, value]) => [label, value, number.format(value) + word(" s", " с")]),
    Math.max(...metrics.map(([, value]) => value)));
  const intro = word(
    "Add a cloud machine to Main, verify its SSH fingerprint and choose Model Server or a ZeroClaw Bot Node. The bot gets a role, a skill and MCP tools. Its chat opens in the same panel.",
    "Добавьте облачную машину в Main, сверьте отпечаток SSH и выберите Model Server или Bot Node с ZeroClaw. Бот получит роль, навык и инструменты MCP. Чат откроется в той же панели.");
  const scenario = word(
    "We used the provider's Ubuntu image. After a restart Main reopened the saved Node. A deliberate SSH interruption left the home worker ready, and the cloud bot became reachable again.",
    "Использовали стандартный образ Ubuntu у провайдера. После перезапуска Main снова подключил сохранённую ноду. При контрольном обрыве домашняя нода оставалась готова, а доступ к облачному боту восстановился.");
  const verified = result.published_reinstall;
  const reinstall = verified ? word(
    `We reinstalled Bot Node from the published RC7 archive. All three instruction files matched byte for byte. The existing Main pairing worked, and the bot read both live model IDs through MCP in ${number.format(verified.chat_seconds)} s.`,
    `Переустановили Bot Node из опубликованного RC7. Все три файла инструкций совпали побайтово. Прежняя привязка к Main сработала, и бот получил оба ID моделей через MCP за ${number.format(verified.chat_seconds)} с.`) : "";
  const guide = word("MODEL-CLUSTER.en.md#add-a-node-from-the-main-panel", "MODEL-CLUSTER.md#добавление-ноды-из-панели-main");
  const noIso = word("MODEL-SERVER.md#use-a-provider-image-without-an-iso", "MODEL-SERVER.ru.md#установка-на-образ-провайдера-без-iso");
  const language = russian ? "ru" : "en";
  return `<section class="feature-measurements" id="main-bot-node-setup" aria-labelledby="main-bot-node-title">` +
    `<h4 id="main-bot-node-title">${word("Add a remote bot from Main", "Подключите облачного бота из Main")}</h4>` +
    `<div class="fixes-update"><div><p>${intro}</p><p>${scenario}</p>${reinstall ? `<p>${reinstall}</p>` : ""}${plot}</div>` +
    `<figure class="bench"><img id="main-bot-panel-preview" width="390" height="844" loading="lazy" decoding="async" ` +
    `src="data:image/png;base64,${mainBotImages[language]}" alt="${word("Main panel with a home model and a ready Bot Node", "Панель Main с домашней моделью и готовой Bot Node")}">` +
    `<figcaption>${word("Live Main panel on a phone-sized screen", "Рабочая панель Main на экране телефона")}</figcaption></figure></div>` +
    `<p><a href="../docs/${guide}">${word("Open the panel guide", "Инструкция по панели")}</a> · ` +
    `<a href="../docs/${noIso}">${word("Install without ISO", "Установка без ISO")}</a> · ` +
    `<a href="../docs/MAIN-PANEL-BOT-NODE-RESULTS.json">${word("Cloud verification result", "Результат облачной проверки")}</a></p></section>`;
}

function nodeMaintenanceCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const state = maintenance.observed;
  const guide = word("MODEL-CLUSTER.en.md#pause-a-node-for-maintenance", "MODEL-CLUSTER.md#пауза-на-время-обслуживания-ноды");
  const screenshot = maintenanceImages[russian ? "ru" : "en"];
  return `<section class="feature-measurements" id="cluster-maintenance" aria-labelledby="maintenance-heading">` +
    `<h4 id="maintenance-heading">${word("Service a Node without cutting off a reply", "Обслужите ноду, пока она дописывает ответ")}</h4>` +
    `<div class="fixes-update"><div><p>${word("Pause the Node in Main and let its active work finish. Main asks before pausing the last available copy of a model. Resume the Node after maintenance.", "Поставьте ноду на паузу в Main и дождитесь завершения её текущей работы. Main запросит подтверждение, если это последняя доступная копия модели. После обслуживания верните ноду в работу.")}</p>` +
    `<ol><li>${word("Vultr completed the stream already in progress.", "Vultr завершил начатый потоковый ответ.")}</li>` +
    `<li>${word("Main refused new requests for the paused model", "Main отклонил новые запросы к приостановленной модели")} (HTTP ${state.new_cloud_http}). ${word("The home model answered through the same Main.", "Домашняя модель ответила через тот же Main.")}</li>` +
    `<li>${word("Main remembered the pause after restart. The cloud model answered again after resuming from the panel.", "Main сохранил паузу после перезапуска. Облачная модель снова ответила после возвращения ноды в работу из панели.")}</li></ol></div>` +
    `<figure class="bench"><img width="390" height="844" loading="lazy" decoding="async" src="data:image/png;base64,${screenshot}" alt="${word("Main panel during the measured maintenance check", "Панель Main во время проверки режима обслуживания")}"><figcaption>${word("Main on a phone-sized screen", "Main на экране телефона")}</figcaption></figure></div>` +
    `<p><a href="../docs/${guide}">${word("How to pause a Node", "Как поставить ноду на паузу")}</a> · <a href="../docs/CLUSTER-NODE-MAINTENANCE-RESULTS.json">${word("Live test", "Живой тест")}</a></p></section>`;
}

function nodeBackgroundCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const guide = word("MODEL-CLUSTER.en.md#queue-a-background-inference-job", "MODEL-CLUSTER.md#запуск-фоновой-задачи");
  const screenshot = backgroundImages[russian ? "ru" : "en"];
  const answer = escapeMarkup(backgroundProof.observed.real_answer);
  const test = word(
    `In the live test, we queued 9 + 6 on Vultr, closed the tab, restarted Main and reopened the saved answer (${answer}). A separate SSH interruption left an unknown outcome under the same job ID. The home Node stayed ready.`,
    `В живом тесте поставили на Vultr задачу 9 + 6, закрыли вкладку, перезапустили Main и открыли сохранённый ответ (${answer}). При отдельном обрыве SSH результат остался неизвестным, а номер задачи сохранился. Домашняя нода оставалась готова.`);
  return `<section class="feature-measurements" id="cluster-background-jobs" aria-labelledby="background-heading">` +
    `<h4 id="background-heading">${word("Send work and return for the result", "Отправьте задачу и вернитесь за результатом")}</h4>` +
    `<div class="fixes-update"><div><p>${word("Choose a Node and queue a prompt from Main. Close the tab while it waits for the model. Open Job history later to see the original receipt, including older jobs.", "Выберите ноду и поставьте запрос в очередь из Main. Вкладку можно закрыть, пока задача ждёт модель. Позже откройте историю и найдите задачу по номеру. Более ранние записи доступны на следующих страницах.")}</p><p>${test}</p>` +
    `<p>${word("Review aligned the background timeout and thinking preference with interactive requests. Finished receipts stay in the history and free up queue space.", "После ревью у фоновых запросов и интерактивных запросов одинаковые настройки рассуждений и лимит ожидания. Завершённые записи остаются в истории и освобождают место в очереди.")}</p></div>` +
    `<figure class="bench"><img width="390" height="844" loading="lazy" decoding="async" src="data:image/png;base64,${screenshot}" alt="${word("Main background jobs on a phone-sized screen", "Фоновые задачи Main на экране телефона")}"><figcaption>${word("Live Main panel", "Рабочая панель Main")}</figcaption></figure></div>` +
    `<p><a href="../docs/${guide}">${word("Run a background job", "Запустить фоновую задачу")}</a> · <a href="../docs/CLUSTER-BACKGROUND-JOBS-RESULTS.json">${word("Live test", "Живой тест")}</a></p></section>`;
}

function nodeLocalPlacementCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const result = localPlacementProof.observed;
  const language = russian ? "ru" : "en";
  const screenshot = localPlacementImages[language];
  const guide = word("MODEL-CLUSTER.en.md#keep-a-task-on-your-own-machines", "MODEL-CLUSTER.md#оставить-задачу-на-своих-компьютерах");
  const rejected = escapeMarkup(String(result.cloud_rejected_for_local_only));
  const home = escapeMarkup(result.local_answer_after_reauthorization);
  const cloud = escapeMarkup(result.explicit_cloud_answer);
  return `<section class="feature-measurements" id="cluster-local-placement" aria-labelledby="local-placement-heading">` +
    `<h4 id="local-placement-heading">${word("Keep a private task at home", "Оставьте приватную задачу дома")}</h4>` +
    `<div class="fixes-update"><div><p>${word("Mark the location of your Nodes. Choose local-only placement for a private task and Main checks the location when it queues the job and again before it runs.", "Отметьте расположение нод. Для приватной задачи выберите только локальные ноды. Main проверит расположение при постановке в очередь и перед исполнением.")}</p>` +
    `<p>${word(`In the live test, Main returned HTTP ${rejected} for a cloud destination on a local-only job. The permitted cloud request returned ${cloud}. After its local label was restored, the home Node returned ${home} for the private task.`,`В живом тесте Main вернул HTTP ${rejected} при попытке отправить локальную задачу в облако. Разрешённый облачный запрос вернул ${cloud}. Когда домашней ноде вернули локальную отметку, она ответила на приватную задачу: ${home}.`)}</p></div>` +
    `<figure class="bench"><img width="390" height="844" loading="lazy" decoding="async" src="data:image/png;base64,${screenshot}" alt="${word("Local-only background work in Main on a phone screen", "Локальные фоновые задачи Main на экране телефона")}"><figcaption>${word("Live Main panel", "Рабочая панель Main")}</figcaption></figure></div>` +
    `<p><a href="../docs/${guide}">${word("Set Node locations", "Настроить расположение нод")}</a> · <a href="../docs/CLUSTER-LOCAL-PLACEMENT-RESULTS.json">${word("Live test", "Живой тест")}</a></p></section>`;
}

function nodeDiagnosticsCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const language = russian ? "ru" : "en";
  const format = new Intl.NumberFormat(language, {maximumFractionDigits: 2});
  const time = format.format(diagnosticsProof.observed.detect_seconds);
  const modes = word("CLUSTER-NODE-MODES.en.md", "CLUSTER-NODE-MODES.md");
  const test = word(
    `In one live test with Vultr, Main identified a deliberate SSH interruption in ${time} s. The home worker stayed ready. The download used aliases and timing values, with no external browser requests.`,
    `В одном живом тесте Main обнаружил контрольную потерю SSH-связи с Vultr за ${time} с. Домашняя нода оставалась готова. Браузер сохранил файл с условными именами и замерами без внешних запросов.`);
  return `<section class="feature-measurements" id="cluster-diagnostics" aria-labelledby="diagnostics-heading">` +
    `<h4 id="diagnostics-heading">${word("Find out why a Node stopped taking requests", "Узнайте, почему нода перестала принимать запросы")}</h4>` +
    `<div class="fixes-update"><div><p>${word("Read the latest health check and the reason on the Node card. Download a local report with aliases when you need help.", "Посмотрите последнюю проверку и причину на карточке. Если нужна помощь, скачайте локальный отчёт с условными именами.")}</p><p>${test}</p></div>` +
    `<figure class="bench"><img width="390" height="844" loading="lazy" decoding="async" src="data:image/png;base64,${diagnosticsImages[language]}" alt="${word("Main shows a cloud Node unreachable while the home worker is ready", "Main показывает потерю связи с облачной нодой. Домашняя нода готова")}"><figcaption>${word("Live Main panel", "Рабочая панель Main")}</figcaption></figure></div>` +
    `<p><a href="../docs/${modes}">${word("Compare cluster workflows", "Сравнить режимы кластера")}</a> · <a href="../docs/CLUSTER-DIAGNOSTICS-RESULTS.json">${word("Live test", "Живой тест")}</a></p></section>`;
}

function cloudAssistantCase(russian) {
  const word = (en, ru) => russian ? ru : en;
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const seconds = value => format.format(value) + word(" s", " с");
  const { cloud, main, assistants } = cloudClusterLive;
  const title = word("Keep your main model at home and add a rented worker", "Оставьте большую модель дома и добавьте облачную ноду");
  const introduction = word(
    "The same Main address served the home 27B model and the cloud 4B model. The rented Node adds CPU capacity for shorter tasks while the home machine keeps the larger model. Main initiates SSH, so the home network needs no inbound forwarding.",
    "По одному адресу Main доступны домашняя модель 27B и облачная 4B. Арендованная нода берёт короткие задачи, пока домашняя машина держит большую модель. SSH открывает Main, поэтому входящий проброс в домашнюю сеть не нужен.");
  const transit = word(
    `On a Vultr Ubuntu VM with ${cloud.ram_gib} GiB and ${cloud.vcpus} vCPUs, Qwen3‑4B answered through Main in ${seconds(main.inference_seconds)}. When the SSH process was stopped during a test, Main restored the link in ${seconds(main.reconnect_seconds)} and served the next request. The home replica stayed ready.`,
    `На Ubuntu в Vultr с ${cloud.ram_gib} ГиБ и ${cloud.vcpus} vCPU ответ Qwen3‑4B через Main занял ${seconds(main.inference_seconds)}. После контрольного обрыва Main восстановил канал за ${seconds(main.reconnect_seconds)} и обслужил следующий запрос. Домашняя нода оставалась готова.`);
  const plot = featurePlot(word("Connection and response", "Соединение и ответ"),
    word("Vultr CPU Node · separate short tests", "CPU-нода Vultr · отдельные короткие проверки"), [
      [word("Restore SSH", "Восстановить SSH"), main.reconnect_seconds, seconds(main.reconnect_seconds)],
      [word("Answer through Main", "Ответить через Main"), main.inference_seconds, seconds(main.inference_seconds)],
    ], Math.max(main.reconnect_seconds, main.inference_seconds));
  const details = assistants.map(entry => {
    const role = entry.location === "home" ? word("Home VM", "Домашняя VM") : word("Rented VM", "Арендованная VM");
    const specialty = entry.location === "home"
      ? word("release verification", "проверка релизов") : word("cluster operations", "диагностика кластера");
    const context = entry.context_decision
      ? word(`Checked ${format.format(entry.context_decision.request_tokens)} requested tokens against a ${format.format(entry.context_decision.limit)}-token Node limit.`,
             `Сверил запрос на ${format.format(entry.context_decision.request_tokens)} токенов с пределом ноды в ${format.format(entry.context_decision.limit)}.`)
      : "";
    const elapsed = entry.web_seconds === null ? "" : word(
      ` Public research, including the search and reading of the original source, took ${seconds(entry.web_seconds)}.`,
      ` Поиск и чтение первоисточника заняли ${seconds(entry.web_seconds)}.`);
    const mainTime = entry.main_seconds === null ? "" : word(
      ` The context task took ${seconds(entry.main_seconds)}.`, ` Проверка через Main заняла ${seconds(entry.main_seconds)}.`);
    return `<li><strong>${entry.name} · ${role}</strong> · ${entry.model} · ${specialty}<br>${context}${mainTime}${elapsed}</li>`;
  }).join("");
  const guide = word("MODEL-CLUSTER.en.md#connect-a-node-by-ip-from-main", "MODEL-CLUSTER.md#подключение-ноды-по-ip-из-main");
  const roadmap = word("ROADMAP.en.md#main-panel-and-bot-node", "ROADMAP.md#панель-main-и-bot-node");
  const sourceCheck = word(
    "The first cloud run chose documentation for a similarly named product. A scoped retry found the correct URL and skipped the reading step. The final MCP tool combines search and read, and checks the repository and file before returning the source.",
    "Сначала облачный бот выбрал документацию другого продукта с похожим именем. При повторе нашёл правильную ссылку и пропустил чтение. Итоговый MCP-инструмент сам сверяет репозиторий и файл, открывает найденный первоисточник и возвращает его боту.");
  return `<section id="cluster-cloud-assistants" class="feature-measurements" aria-labelledby="cluster-cloud-title">` +
    `<h4 id="cluster-cloud-title">${title}</h4><div class="fixes-update"><div><p>${introduction}</p><p>${transit}</p></div>${plot}</div><ul>${details}</ul>` +
    `<p>${word("Each time covers one observed run under its own model and hardware settings.", "Каждое время относится к конкретному прогону с указанной моделью и машиной.")}</p>` +
    `<details><summary>${word("How the bot verifies its source", "Как бот проверяет источник")}</summary><p>${sourceCheck}</p></details>` +
    `<p><a href="../docs/${guide}">${word("Connect a rented Node", "Подключить облачную ноду")}</a> · ` +
    `<a href="../docs/CLUSTER-CLOUD-ASSISTANTS-RESULTS.json">${word("Results", "Данные замеров")}</a> · ` +
    `<a href="../docs/${roadmap}">${word("Main panel and Bot Node roadmap", "План панели Main и Bot Node")}</a></p></section>`;
}

function ubuntuStartupResults(russian) {
  const { kvm, tcg } = ubuntuStartup.local_same_image_series.summary;
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const seconds = value => format.format(value) + (russian ? " с" : " s");
  const heading = russian ? "Запуск симулятора Ubuntu" : "Starting the Ubuntu simulator";
  const timing = russian ? "До готовности гостя" : "Time to guest readiness";
  const scope = russian ? "Ubuntu 24.04 · 1 vCPU · 1 ГиБ · по 5 запусков" : "Ubuntu 24.04 · 1 vCPU · 1 GiB · 5 boots each";
  const plot = featurePlot(timing, scope, [["KVM", kvm.ready_seconds.median, seconds(kvm.ready_seconds.median)],
    ["TCG", tcg.ready_seconds.median, seconds(tcg.ready_seconds.median)]],
    Math.max(kvm.ready_seconds.median, tcg.ready_seconds.median));
  const total = kvm.api_checks_passed + tcg.api_checks_passed;
  const report = russian
    ? `Медианы на одном компьютере. Сокет управления QEMU появился через ${seconds(kvm.socket_seconds.median)} в обоих режимах. Затем ${total} прогонов прошли проверку API.`
    : `Medians on one host. The QEMU control socket opened in ${seconds(kvm.socket_seconds.median)} with both accelerators. All ${total} boots then passed the API checks.`;
  const help = russian ? "Что делать при задержке" : "Troubleshoot a slow start";
  const helpPath = russian ? "ROBOT-SIMULATION.md#если-симулятор-долго-загружается" : "ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting";
  const evidence = russian ? "Все замеры и диапазоны" : "All timings and ranges";
  const phase = russian ? "Отчёт сохраняет готовность Ubuntu и итог последующей проверки. В тесте с несовпадающим эталоном он показал `check_contract` после штатного завершения гостя."
    : "The report retains Ubuntu readiness and the later verification outcome. With an intentionally mismatched reference, it recorded `check_contract` after a clean guest shutdown.";
  const range = `${seconds(hostedFollowup.min_ready_seconds)}–${seconds(hostedFollowup.max_ready_seconds)}`;
  const followup = russian
    ? `В GitHub Actions ${hostedFollowup.total_ready} гостей TCG дошли до готовности за ${range}. У ${hostedFollowup.with_explicit_verdict} есть итог проверки API или MCP.`
    : `On GitHub Actions, ${hostedFollowup.total_ready} TCG guests reached readiness in ${range}. ${hostedFollowup.with_explicit_verdict} receipts also record the API or MCP verdict.`;
  const firmware = russian ? "Штатная прошивка Fedora 45" : "Fedora 45 firmware";
  const firmwareScope = russian ? "С подписанной прошивкой Fedora на хосте Ubuntu проверили Robot X, симулятор и дообучение на CPU. Отдельный первый запуск на Fedora можно прислать в обсуждение проекта."
    : "With signed Fedora firmware on an Ubuntu host, we verified Robot X, simulation, and CPU training. The project discussion accepts first-run reports from independent Fedora systems.";
  return `<section class="feature-measurements" id="ubuntu-startup"><h3>${heading}</h3>${plot}` +
    `<p>${phase.replace("`check_contract`", "<code>check_contract</code>")}</p>` +
    `<p class="caption">${report} <a href="../docs/UBUNTU-STARTUP-PHASE-RESULTS.json">${evidence}</a> · ` +
    `<a href="../docs/${helpPath}">${help}</a></p>` +
    `<p class="caption">${followup} <a href="../docs/UBUNTU-HOSTED-STARTUP-FOLLOWUP-RESULTS.json">${russian ? "Замеры на раннерах GitHub" : "GitHub runner timings"}</a></p>` +
    `<h4 id="fedora-firmware">${firmware}</h4><p>${firmwareScope}</p>` +
    `<p class="caption"><a href="../docs/FEDORA-FIRMWARE-RESULTS.json">${russian ? "Проверки прошивки" : "Firmware results"}</a> · ` +
    `<a href="https://github.com/ZoriyAI/Robot-System/discussions/86">${russian ? "Первый запуск" : "Report a first run"}</a></p></section>`;
}

function studioStartupResults(russian) {
  const locale = russian ? "ru" : "en";
  const format = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });
  const heading = russian ? "Запуск симулятора из Studio" : "Starting the simulator from Studio";
  const summary = russian
    ? "В разделе «Инструменты» или «Навыки» выберите аппаратное ускорение KVM или эмуляцию TCG. Studio показывает последний наблюдаемый этап загрузки и позволяет скачать отчёт."
    : "In Tools or Skills, choose KVM hardware acceleration or TCG CPU emulation. Studio shows the latest observed boot stage and provides a downloadable report.";
  const rows = studioStartup.checks.map(row =>
    `<li><b>${row.accelerator.toUpperCase()}</b><span>${format.format(row.receipt.ready_seconds)}${russian ? " с" : " s"}</span></li>`).join("");
  const label = russian ? "Время до готовности Ubuntu в двух запусках через Studio" : "Time to Ubuntu readiness in two Studio launches";
  const caption = russian ? "Строка статуса из запущенной Studio" : "Status from the running Studio";
  const guide = russian ? "ROBOT-SIMULATION.md#если-симулятор-долго-загружается" : "ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting";
  const details = russian ? "Результаты запуска Studio" : "Studio startup receipts";
  const hosted = russian
    ? `Выборка GitHub Actions включает успешные проверки (${hostedStartup.observations.length}) и запуски Ubuntu в TCG (${hostedStartup.successful_startups}). Медиана до готовности ${format.format(hostedStartup.median_ready_seconds)} с.`
    : `${hostedStartup.observations.length} selected successful GitHub Actions runs recorded ${hostedStartup.successful_startups} TCG guest starts. Median readiness was ${format.format(hostedStartup.median_ready_seconds)} s.`;
  const screenshot = `<figure class="fixes-preview"><img id="studio-boot-stage-preview" loading="lazy" width="336" height="${russian ? 26 : 25}" ` +
    `src="data:image/png;base64,${studioBootImages[locale]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section id="studio-simulator-startup" class="feature-measurements"><h3>${heading}</h3><div class="fixes-update">` +
    `<div><p>${summary}</p><ul class="lora-results" aria-label="${label}">${rows}</ul><p class="caption">` +
    `<a href="../docs/STUDIO-SIMULATOR-STARTUP-RESULTS.json">${details}</a> · <a href="../docs/${guide}">${russian ? "Как запустить" : "How to launch"}</a></p></div>` +
    `${screenshot}</div><p class="caption">${hosted} <a href="../docs/HOSTED-SIMULATOR-STARTUP.json">${russian ? "Сверка CI" : "CI receipts"}</a></p></section>`;
}

function ownCorpusResults(russian) {
  const { heldout_before: before, heldout_after: after } = sft.qemu;
  const times = sftProjection.summary;
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const fraction = (value) => `${value} / ${after.generation_examples}`;
  const time = (value) => format.format(value / 1000) + (russian ? " с" : " s");
  const goal = russian ? "Точные ответы на отдельной выборке" : "Exact answers on held-out requests";
  const setup = russian ? "Qwen2.5‑0.5B‑Instruct · 20 ГиБ · 4 vCPU" : "Qwen2.5‑0.5B‑Instruct · 20 GiB · 4 vCPU";
  const speed = russian ? "Время прямого и обратного прохода" : "Forward and backward time";
  const speedScope = russian ? "Нативный CPU · один длинный батч · медианы 5 пар" : "Native CPU · one long batch · median of five pairs";
  const heading = russian ? "Что вышло на своих данных" : "What the custom data changed";
  const quality = featurePlot(goal, setup, [
    [russian ? "Исходная" : "Base model", before.generation_exact, fraction(before.generation_exact)],
    [russian ? "Частый ответ" : "Most common", before.most_common_baseline_exact, fraction(before.most_common_baseline_exact)],
    [russian ? "С адаптером" : "With adapter", after.generation_exact, fraction(after.generation_exact)],
  ], after.generation_examples);
  const projection = featurePlot(speed, speedScope, [
    [russian ? "Все позиции" : "All positions", times.full.median_ms, time(times.full.median_ms)],
    [russian ? "Только ответ" : "Answer only", times.assistant_positions.median_ms, time(times.assistant_positions.median_ms)],
  ], Math.max(times.full.median_ms, times.assistant_positions.median_ms));
  return `<section class="feature-measurements" id="own-corpus-results"><h3>${heading}</h3><div class="split">${quality}${projection}</div>` +
    `<p class="caption"><a href="../docs/SFT-RESULTS.json">${russian ? "Полный прогон и восстановление" : "Full run and recovery"}</a> · ` +
    `<a href="../docs/SFT-PROJECTION-RESULTS.json">${russian ? "Замеры оптимизации" : "Projection measurements"}</a></p></section>`;
}

function studioTrainingPackage(russian) {
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 3 });
  const { heldout_before: before, heldout_after: after, elapsed_ms: elapsed, optimizer_steps: steps } = studioTraining.training;
  const { train, heldout } = studioTraining.package_manifest.examples;
  const env = russian ? "Ubuntu QEMU/KVM · 20 ГиБ · 4 vCPU" : "Ubuntu QEMU/KVM · 20 GiB · 4 vCPU";
  const result = russian ? "Точные ответы Qwen2.5‑0.5B‑Instruct" : "Exact answers from Qwen2.5‑0.5B‑Instruct";
  const plot = featurePlot(result, env, [
    [russian ? "До" : "Before", before.generation_exact, `${before.generation_exact}/${heldout}`],
    [russian ? "После" : "After", after.generation_exact, `${after.generation_exact}/${heldout}`],
  ], heldout);
  const seconds = format.format(elapsed / 1000) + (russian ? " с" : " s");
  const summary = russian ? `${train} примера обучения, ${heldout} для проверки. ${steps} шага оптимизатора заняли ${seconds}. ISO выбрали повторно после обновления страницы.`
    : `${train} training examples and ${heldout} held-out. ${steps} optimizer steps took ${seconds}. Studio reopened the same ISO after a page refresh.`;
  const title = russian ? "От своих примеров до адаптера" : "From your examples to a trained adapter";
  const caption = russian ? "Форма сборки ISO в работающей Studio" : "The live Studio package form";
  const how = russian ? "Собрать свой пакет" : "Build your own package";
  const dest = russian ? "CPU-TRAINING.md#сборка-учебного-iso-в-studio" : "CPU-TRAINING.en.md#build-the-training-iso-in-studio";
  const actual = russian ? "Результат VM" : "VM result";
  const verified = russian ? "Проверка выбора файлов" : "File picker verification";
  const language = russian ? "ru" : "en";
  const image = `<figure class="fixes-preview"><img id="studio-training-package-preview" loading="lazy" width="370" height="${russian ? 1200 : 1175}" ` +
    `src="data:image/png;base64,${studioTrainingImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="studio-training-package"><h3>${title}</h3><div class="fixes-update"><div>${plot}` +
    `<p class="caption">${summary} <a href="../docs/${dest}">${how}</a> · ` +
    `<a href="../docs/TRAINING-STUDIO-PACKAGER-RESULTS.json">${actual}</a> · ` +
    `<a href="../docs/STUDIO-TRAINING-FILE-RESULTS.json">${verified}</a></p></div>${image}</div></section>`;
}

function loraMeasurements(russian) {
  const configurations = [["0.5B", 20], ["0.5B", 30], ["0.5B", 50], ["1.5B", 50]];
  const rows = configurations.map(([size, ram]) => {
    const run = training.lora.findLast(item => item.model.endsWith(size) && item.ram_gib === ram);
    if (!run) throw new Error(`Missing LoRA measurement for ${size} / ${ram} GiB`);
    return [size, ram, run];
  });
  const locale = russian ? "ru-RU" : "en-US";
  const seconds = new Intl.NumberFormat(locale, { maximumFractionDigits: 3 });
  const memory = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });
  const gib = russian ? "ГиБ" : "GiB";
  const heading = russian ? "Сколько занял пример с Qwen2.5" : "How long the Qwen2.5 example took";
  const summary = russian
    ? "В каждом прогоне — 4 vCPU и одинаковый тест на 32 ранее не показанных командах. Стрелка показывает, сколько команд модель распознала до и после дообучения. RSS — пик памяти процесса обучения."
    : "Each run used 4 vCPUs and tested the same 32 previously unseen commands. The arrow shows how many commands the model recognized before and after fine-tuning. RSS is the training process's peak memory.";
  const samples = rows.map(([size, ram, run]) => {
    const quality = `${run.heldout_before.correct}/${run.heldout_before.examples} → ${run.heldout_after.correct}/${run.heldout_after.examples}`;
    return `<li><strong>${size} · ${ram} ${gib}</strong><span>${seconds.format(run.elapsed_ms / 1000)} ${russian ? "с" : "s"} · RSS ${memory.format(run.peak_rss_kib / 1024 ** 2)} ${gib}</span><b>${quality}</b></li>`;
  }).join("");
  const evidence = russian ? "Исходные прогоны и параметры" : "Raw runs and settings";
  const explanation = russian
    ? "Это наблюдения отдельных прогонов. По ним можно выбрать стартовый размер модели и RAM. Сравнение скорости требует повторов с одинаковыми настройками."
    : "These individual observations help you choose a starting model size and RAM allocation. Compare speed with repeated runs under matching settings.";
  return `<section class="cost-card" id="lora-results"><div class="section-head"><h3>${heading}</h3><p class="caption">${summary}</p></div>` +
    `<ul class="lora-results">${samples}</ul><p class="caption">${explanation} · <a href="../docs/CPU-TRAINING-RESULTS.json">${evidence}</a></p></section>`;
}

function trainingEvaluationResults(russian) {
  const labels = russian ? ["По одному", "Группами"] : ["One at a time", "Batched"];
  const scope = russian ? "Qwen2.5‑0.5B · 12 отложенных примеров" : "Qwen2.5‑0.5B · 12 held-out examples";
  const format = new Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 2 });
  const names = russian ? ["До LoRA", "После LoRA"] : ["Before LoRA", "After LoRA"];
  const graphs = sftBatch.observations.map(({ median_seconds: result }, index) => {
    const values = [result.single, result.batch];
    return featurePlot(names[index], scope, values.map((value, item) =>
      [labels[item], value, format.format(value) + (russian ? " с" : " s")]), Math.max(...values));
  }).join("");
  const heading = russian ? "Быстрее проверка ответов при обучении" : "Faster answer evaluation during training";
  const text = russian
    ? "Обе проверки дали одинаковые тексты на всех примерах. В отдельной VM с 20 ГиБ новый ISO обучил адаптер за 24 шага, затем загрузил его заново и повторил проверку. На отложенных примерах результат вырос с 3 до 10 точных ответов из 12."
    : "Both methods generated identical texts on every example. In a separate 20 GiB VM, the new ISO trained the adapter for 24 steps, reloaded it and reran the checks. Held-out accuracy moved from 3 to 10 exact answers out of 12.";
  const source = russian ? "Все сравнения и результат ISO" : "All comparisons and the ISO result";
  return `<section class="feature-measurements" id="training-eval-results"><h3>${heading}</h3>` +
    `<div class="preset-charts">${graphs}</div><p class="caption">${text} ` +
    `<a href="../docs/SFT-BATCHED-EVAL-RESULTS.json">${source}</a></p></section>`;
}

function modelMemoryResults(russian) {
  const heading = russian ? "Память во время работы модели" : "Memory while the model runs";
  const title = russian ? "Расчёт памяти перед запуском" : "Memory estimate before launch";
  const scope = russian ? "Ubuntu 24.04 · 32 ГиБ · 4 vCPU · контекст 4096" : "Ubuntu 24.04 · 32 GiB · 4 vCPU · 4096 context";
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const gib = bytes => format.format(bytes / 2**30) + (russian ? " ГиБ" : " GiB");
  const mib = bytes => format.format(Math.round(bytes / 2**20)) + (russian ? " МиБ" : " MiB");
  const [small, large] = modelMemory.models;
  const plot = featurePlot(title, scope, [["Qwen3‑0.6B", small.accounted.estimate_bytes, gib(small.accounted.estimate_bytes)],
    ["Qwen3‑4B", large.accounted.estimate_bytes, gib(large.accounted.estimate_bytes)]],
    Math.max(small.accounted.estimate_bytes, large.accounted.estimate_bytes));
  const { current_bytes: idle, limit_bytes: limit } = large.accounted;
  const explanation = russian
    ? `После запуска Qwen3‑4B ядро учло ${mib(idle)} за этой службой. Лимит службы был ${gib(limit)}. Часть кэша модели уже могла учитываться у других процессов. Перед увеличением контекста смотрите и общую доступную память гостя.`
    : `After Qwen3‑4B started, Linux charged ${mib(idle)} to its service. The service limit was ${gib(limit)}. Other guest processes may own some of the model's cached pages. Check available guest memory before increasing context.`;
  const guides = russian ? ["MODEL-SERVER.ru.md#память-активной-модели", "Как читать расчёт, пик и swap", "Замеры и сверка с ядром"]
    : ["MODEL-SERVER.md#read-live-memory", "Read the estimate, peak and swap", "Measurements and kernel readback"];
  const language = russian ? "ru" : "en";
  const caption = russian ? "Панель запущенной Qwen3‑4B в Ubuntu VM" : "Qwen3‑4B running in the Ubuntu VM";
  const panel = `<figure class="fixes-preview"><img id="model-memory-preview" loading="lazy" width="358" height="${russian ? 657 : 609}" ` +
    `src="data:image/png;base64,${modelMemoryImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="model-memory-results"><h3>${heading}</h3><div class="fixes-update"><div>${plot}` +
    `<p class="caption">${explanation} <a href="../docs/${guides[0]}">${guides[1]}</a> · ` +
    `<a href="../docs/MODEL-MEMORY-RESULTS.json">${guides[2]}</a></p></div>${panel}</div></section>`;
}

function modelActivationResults(russian) {
  const { before, after } = activation.summary;
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 1 });
  const time = (value) => format.format(value) + (russian ? " мс" : " ms");
  const heading = russian ? "Когда активная модель уже подходит" : "When the right model is already running";
  const title = russian ? "Применение тех же настроек" : "Reapply unchanged settings";
  const setup = russian ? "32 ГиБ · 4 vCPU · 5 чередующихся пар" : "32 GiB · 4 vCPU · 5 alternating pairs";
  const text = russian ? "Замер от запроса панели до завершения смены настроек. Для нового ответа модель продолжает использовать CPU."
    : "Time from the dashboard request to job completion. Requests to the model continue to use the CPU.";
  const plot = featurePlot(title, setup, [["preview.2", before.median_ms, time(before.median_ms)],
    ["preview.3", after.median_ms, time(after.median_ms)]], Math.max(before.median_ms, after.median_ms));
  return `<section class="feature-measurements" id="model-activation-results"><h3>${heading}</h3>${plot}` +
    `<p class="caption">${text} <a href="../docs/MODEL-ACTIVATION-RESULTS.json">${russian ? "Все замеры и восстановление" : "All measurements and recovery"}</a></p></section>`;
}

function cpuPresetResults(russian) {
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const seconds = value => format.format(value / 1000) + (russian ? " с" : " s");
  const standard = cpuPresets.summary["standard-f16"];
  const ngram = cpuPresets.summary["ngram-f16"];
  const names = russian ? ["Повторяющийся JSON", "Длинный реестр", "Инструменты камеры"]
    : ["Repeated JSON", "Long registry", "Camera tools"];
  const plots = ["repeated-json", "registry", "camera-tools"].map((workload, index) => {
    const before = standard[workload].wall_ms.median, after = ngram[workload].wall_ms.median;
    return featurePlot(names[index], russian ? "Медиана полного времени · F16" : "Median total time · F16",
      [[russian ? "Обычная" : "Standard", before, seconds(before)], ["N-gram", after, seconds(after)]],
      Math.max(before, after));
  }).join("");
  const decode = rate => format.format(rate) + (russian ? " ток./с" : " tokens/s");
  const before = decode(standard["repeated-json"].predicted_per_second.median);
  const after = decode(ngram["repeated-json"].predicted_per_second.median);
  const description = russian
    ? `Qwen3‑4B · 32 ГиБ · 4 vCPU. В повторяющемся JSON генерация выросла с ${before} до ${after}. В каждом сочетании настроек и задачи четыре повтора, всего 48, все ответы совпали с эталоном.`
    : `Qwen3‑4B · 32 GiB · 4 vCPUs. Repeated JSON decode went from ${before} to ${after}. Each preset and workload had four runs. All 48 answers matched the reference.`;
  const manual = russian ? "MODEL-SERVER.ru.md#сохранение-и-сравнение-замеров" : "MODEL-SERVER.md#save-and-compare-measurements";
  const title = russian ? "Какие настройки ускоряют ответ" : "Which settings shorten the wait";
  const raw = russian ? "Все замеры, включая Q8" : "All timings, including Q8";
  const guide = russian ? "Как повторить в панели" : "Repeat from the dashboard";
  const locale = russian ? "ru" : "en";
  const caption = russian ? "Сравнение двух настроек после перезапуска VM" : "Two presets compared after a VM restart";
  const history = russian ? "Проверка сохранения и скачивания" : "Persistence and export check";
  const photo = `<figure class="fixes-preview"><img id="model-compare-preview" loading="lazy" width="324" height="${russian ? 264 : 239}" ` +
    `src="data:image/png;base64,${modelComparisonImages[locale]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="cpu-preset-results"><h3>${title}</h3><div class="preset-charts">${plots}</div>` +
    `<div class="fixes-update"><p class="caption">${description} <a href="../docs/MODEL-CPU-PRESET-RESULTS.json">${raw}</a> · ` +
    `<a href="../docs/${manual}">${guide}</a> · ` +
    `<a href="../docs/MODEL-BENCHMARK-HISTORY-RESULTS.json">${history}</a></p>${photo}</div></section>`;
}

function warmPrefixResults(russian) {
  const { cold, warm } = warmPrefix.summary;
  const language = russian ? "ru" : "en";
  const format = new Intl.NumberFormat(language, { maximumFractionDigits: 3 });
  const rate = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const seconds = value => format.format(value / 1_000) + (russian ? " с" : " s");
  const labels = russian ? ["Новый запрос", "Повторный запрос"] : ["New request", "Follow-up"];
  const method = russian ? "Медианы пяти пар · Qwen3‑4B · CPU" : "Medians of five pairs · Qwen3‑4B · CPU";
  const chart = (title, key) => {
    const values = [cold[key].median, warm[key].median];
    return featurePlot(title, method, values.map((value, index) => [labels[index], value, seconds(value)]),
      Math.max(...values));
  };
  const heading = russian ? "Повторный вопрос к тому же контексту" : "A follow-up to the same context";
  const firstText = russian ? "До первого текста" : "Time to first text";
  const complete = russian ? "До полного ответа" : "Time to complete answer";
  const caption = russian ? "Сохранённый замер в панели Model Server" : "Saved measurement in the Model Server dashboard";
  const outputRate = rate.format(cold.predicted_per_second.median) + "–" + rate.format(warm.predicted_per_second.median);
  const reused = format.format(warm.cache_n.median);
  const explanation = russian
    ? `llama.cpp повторно использовала ${reused} токена начала запроса. Все десять ответов совпали с эталоном. Генерация оставалась на уровне ${outputRate} ток./с. Первый запрос обработал весь реестр.`
    : `llama.cpp reused ${reused} tokens from the start of the prompt. All ten answers matched the reference. Text generation ran at ${outputRate} tokens/s. The first request processed the entire registry.`;
  const docs = russian
    ? ["MODEL-SERVER.ru.md#замерьте-повторный-запрос-к-тому-же-контексту", "Повторить в панели", "Все пары замеров"]
    : ["MODEL-SERVER.md#measure-a-follow-up-on-the-same-context", "Repeat in the dashboard", "All measurement pairs"];
  const panel = `<figure class="fixes-preview"><img id="model-warm-followup-preview" loading="lazy" width="324" height="${russian ? 284 : 262}" ` +
    `src="data:image/png;base64,${warmPrefixImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="model-warm-prefix-results"><h3>${heading}</h3><div class="preset-charts">` +
    chart(firstText, "first_content_ms") + chart(complete, "total_ms") + `</div><div class="fixes-update">` +
    `<p class="caption">${explanation} <a href="../docs/${docs[0]}">${docs[1]}</a> · ` +
    `<a href="../docs/MODEL-WARM-PREFIX-RESULTS.json">${docs[2]}</a></p>${panel}</div></section>`;
}

function repackResults(russian) {
  const { repack, standard } = repackLab.summary;
  const format = new Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 2 });
  const seconds = value => format.format(value / 1000) + (russian ? " с" : " s");
  const labels = russian ? ["С переупаковкой", "Без переупаковки"] : ["Repacking on", "Repacking off"];
  const method = russian ? "Qwen3‑4B · 4 vCPU · контекст 4096" : "Qwen3‑4B · 4 vCPU · 4096 context";
  const tasks = russian ? ["Повторяющийся JSON", "Поиск в реестре"] : ["Repeated JSON", "Registry lookup"];
  const charts = ["repeated-json", "registry"].map((task, index) => {
    const timings = [repack[task].wall_ms.median, standard[task].wall_ms.median];
    return featurePlot(tasks[index], method, timings.map((value, ii) => [labels[ii], value, seconds(value)]),
      Math.max(...timings));
  }).join("");
  const heading = russian ? "Когда переупаковка весов мешает скорости" : "When repacking weights adds latency";
  const text = russian
    ? "На i5-13400F отключение переупаковки сократило время в обеих задачах. Всего пять настроек, по четыре повтора на задачу. Все 40 ответов совпали с эталоном. Дополнительная модель для чернового вывода замедлила эти запросы."
    : "Turning off repacking shortened both tasks on i5-13400F. Five profiles ran four repetitions per task. All 40 answers matched. A second model used to draft tokens took longer on these requests.";
  return `<section class="feature-measurements" id="model-repack-results"><h3>${heading}</h3><div class="preset-charts">${charts}</div>` +
    `<p class="caption">${text} <a href="../docs/MODEL-CPU-REPACK-RESULTS.json">${russian ? "Все замеры" : "All measurements"}</a></p></section>`;
}

function contextFitResults(russian) {
  const language = russian ? "ru" : "en";
  const trial = contextFit.phone.find(row => row.language === language);
  const number = new Intl.NumberFormat(language);
  const size = new Intl.NumberFormat(language, {maximumFractionDigits: 2});
  const tokens = number.format(trial.f16.suggested_context);
  const original = number.format(trial.f16.context);
  const budget = size.format(trial.f16.budget / 2 ** 30);
  const ram = size.format(trial.at_suggestion.estimated / 2 ** 30);
  const title = russian ? "Какой контекст попробовать при нехватке памяти" : "Which context to try when RAM is tight";
  const text = russian
    ? `Если текущая оценка не укладывается в лимит, панель предлагает меньший контекст. При тестовом лимите ${budget} ГиБ для Qwen3‑30B‑A3B Q4 с кэшем F16 она предложила ${tokens} вместо ${original} токенов. Оценка стала ${ram} ГиБ. Были прочитаны метаданные модели. Сверка с реальным запуском ведётся отдельно.`
    : `When an estimate exceeds the current budget, the dashboard suggests a smaller context. With a ${budget} GiB test budget and Qwen3‑30B‑A3B Q4 with F16 cache, it suggested ${tokens} instead of ${original} tokens. The estimate became ${ram} GiB. This check read real model metadata. Launch calibration is tracked separately.`;
  const capture = russian ? "Подсказка по контексту на экране телефона" : "Context suggestion on a phone";
  return `<section class="feature-measurements" id="model-fit-context"><h3>${title}</h3><div class="fixes-update">` +
    `<div><p>${text}</p><p class="caption"><a href="../docs/MODEL-CONTEXT-FIT-RESULTS.json">${russian ? "Результаты проверки" : "Test results"}</a></p></div>` +
    `<figure class="fixes-preview"><img loading="lazy" width="298" height="${russian ? 533 : 488}" ` +
    `src="data:image/png;base64,${contextFitImages[language]}" alt="${capture}"><figcaption>${capture}</figcaption></figure></div></section>`;
}

function kvPlannerResults(russian) {
  const language = russian ? "ru" : "en";
  const formatter = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const cache = kvLab.checks.filter(row => row.model === "qwen3-4b" && row.context === 32768);
  const unit = russian ? " ГиБ" : " GiB";
  const rows = cache.map(row => [row.cache === "f16" ? "F16" : "Q8", row.observed_kv_mib,
    formatter.format(row.observed_kv_mib / 1024) + unit]);
  const title = russian ? "Оценка RAM перед запуском" : "Estimate RAM before loading";
  const heading = russian ? "Размер кэша контекста по замеру движка" : "Context cache measured by llama.cpp";
  const scope = russian ? "Qwen3‑4B · 32 768 токенов · QEMU/KVM" : "Qwen3‑4B · 32,768 tokens · QEMU/KVM";
  const text = russian
    ? "Выберите модель из библиотеки, контекст и тип кэша. Панель покажет расчёт памяти и текущий лимит. В шести проверках объём кэша совпал с фактическим выделением памяти llama.cpp."
    : "Choose an installed model, context and cache type. The dashboard estimates memory and shows the current budget. The planned cache size matched the llama.cpp allocation in six checks.";
  const doc = russian ? "MODEL-SERVER.ru.md#оцените-ram-перед-запуском" : "MODEL-SERVER.md#estimate-ram-before-loading";
  const caption = russian ? "Расчёт для Qwen3‑4B на 32 768 токенов с кэшем Q8" : "Qwen3‑4B estimate at 32,768 tokens and Q8 cache";
  const image = `<figure class="fixes-preview"><img id="model-ram-planner-preview" loading="lazy" width="324" height="343" ` +
    `src="data:image/png;base64,${ramPlannerImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  const chart = featurePlot(heading, scope, rows, Math.max(...cache.map(row => row.observed_kv_mib)));
  return `<section class="feature-measurements" id="model-kv-cache-results"><h3>${title}</h3><div class="fixes-update">` +
    `<div>${chart}<p class="caption">${text} <a href="../docs/${doc}">${russian ? "Как проверить" : "How to check"}</a> · ` +
    `<a href="../docs/MODEL-KV-CACHE-RESULTS.json">${russian ? "Все замеры" : "All measurements"}</a></p></div>${image}</div></section>`;
}

function clientTrafficResults(russian) {
  const language = russian ? "ru" : "en";
  const formatter = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const seconds = value => formatter.format(value) + (russian ? " с" : " s");
  const { numeric_rows: calls, time_seconds: commandElapsed } = trafficLab.opencode;
  const rows = [...calls].reverse().map((call, index) => [
    (russian ? "Запрос " : "Request ") + (index + 1), call.wall_ms, seconds(call.wall_ms / 1000),
  ]);
  const chart = featurePlot(russian ? "Время каждого запроса к VM" : "Time for each VM request",
    "OpenCode 1.19.0 · Qwen3‑4B · QEMU/KVM", rows, Math.max(...calls.map(call => call.wall_ms)));
  const heading = russian ? "Что происходит после запроса в OpenCode" : "What happens after a request in OpenCode";
  const text = russian
    ? `OpenCode прочитал контрольный файл и вернул нужное значение за ${seconds(commandElapsed)}. График показывает время трёх обращений к VM. В панели видно ожидание первого текста и скорость генерации, когда движок их сообщает. Текст разговора в отчёт не попадает.`
    : `OpenCode read a test file and returned the expected value in ${seconds(commandElapsed)}. The chart shows the three requests that reached the VM. The dashboard shows wait time for the first text and the reported generation rate when available. The report excludes conversation text.`;
  const guide = russian ? "MODEL-SERVER.ru.md#проверьте-запросы-из-клиента" : "MODEL-SERVER.md#inspect-client-requests";
  const caption = russian ? "Записи о завершённых запросах в панели на телефоне" : "Completed requests in the mobile dashboard";
  const image = `<figure class="fixes-preview"><img id="model-traffic-phone-preview" loading="lazy" width="324" height="435" ` +
    `src="data:image/png;base64,${trafficImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="model-client-traffic"><h3>${heading}</h3><div class="fixes-update">` +
    `<div>${chart}<p class="caption">${text} <a href="../docs/${guide}">${russian ? "Где смотреть" : "Where to look"}</a> · ` +
    `<a href="../docs/MODEL-TRAFFIC-RESULTS.json">${russian ? "Все замеры" : "All timings"}</a></p></div>${image}</div></section>`;
}

function cpuToolTask(russian) {
  const language = russian ? "ru" : "en";
  const format = new Intl.NumberFormat(language, { maximumFractionDigits: 1 });
  const label = (en, ru) => russian ? ru : en;
  const {fresh_sessions: runs, node, passes, tool_workflow_passes: toolPasses} = cpuToolLab;
  const metrics = [
    {id: "time", title: label("Full workflow time", "Полное время"), units: label(" s", " с"),
      value: run => run.elapsed_seconds},
    {id: "input", title: label("Largest request", "Самый длинный запрос"), units: label(" tokens", " токенов"),
      value: run => Math.max(0, ...run.node_requests.map(row => row.input_tokens).filter(Number.isFinite)) || null},
  ];
  const controls = metrics.map(({id, title}, index) => '<button class="chip" type="button" aria-pressed="' +
    String(index === 0) + '" aria-controls="cpu-tool-' + id + '">' + title + '</button>').join("");
  const plots = metrics.map(({id, title, units, value}, index) => {
    const numbers = runs.map(value);
    const rows = runs.map((run, i) => [label("Session ", "Сессия ") + run.session, numbers[i],
      numbers[i] === null ? label("Unavailable", "Нет данных") : format.format(numbers[i]) + units]);
    return '<div id="cpu-tool-' + id + '"' + (index ? " hidden" : "") + '>' +
      featurePlot(title, "", rows, Math.max(1, ...numbers)) + '</div>';
  }).join("");
  const heading = label("OpenCode reads, edits and runs a test", "OpenCode читает, исправляет и запускает тест");
  const result = label(
    `On one ${node.ram_gib} GiB KVM CPU node through Main, Qwen3.8‑27B Q4_K_M passed the read, edit and test actions in ${toolPasses} of ${runs.length} sessions. OpenCode returned a final reply in ${passes} sessions. The third reached the deadline after its test passed.`,
    `На ноде KVM с ${node.ram_gib} ГиБ модель Qwen3.8‑27B Q4_K_M выполнила чтение, правку и тест в ${toolPasses} из ${runs.length} сессий через Main. В ${passes} сессиях OpenCode вернул итоговый ответ. В третьей время истекло после успешного теста.`);
  return '<section class="feature-measurements" id="cpu-tool-task"><h3>' + heading + '</h3><p>' + result + '</p>' +
    '<div class="cpu-tool-controls" data-showcase-switch role="group" aria-label="' +
    label("Compare by", "Сравнить по") + '" hidden>' + controls + '</div>' + plots +
    '<p><a href="../docs/OPENCODE-CPU-TOOL-TASK-RESULTS.json">' +
    label("Task, environment and per-request measurements", "Задача, стенд и замеры каждого запроса") +
    '</a></p></section>';
}

function downloadResumeResults(russian) {
  const language = russian ? "ru" : "en";
  const formatter = new Intl.NumberFormat(language, { maximumFractionDigits: 1 });
  const mib = value => formatter.format(value / 1048576) + (russian ? " МиБ" : " MiB");
  const { saved_bytes: saved, second_request_bytes: transferred, total_bytes: size } = resumeLab.weights;
  const rows = russian ? ["Уже на диске", "Докачали"] : ["Already on disk", "Downloaded on retry"];
  const chart = featurePlot(russian ? "Одна загрузка, два запроса" : "One download across two requests",
    "Qwen3 0.6B Q8_0 · Hugging Face · QEMU/KVM",
    [[rows[0], saved, mib(saved)], [rows[1], transferred, mib(transferred)]], size);
  const heading = russian ? "Докачка GGUF после обрыва" : "Continue an interrupted GGUF download";
  const text = russian
    ? "После обрыва связи и перезапуска панели выбрали ту же ревизию. Загрузка продолжилась с сохранённого места. Контрольная сумма готового файла совпала, и модель появилась в библиотеке."
    : "After the connection dropped and the dashboard restarted, we selected the same revision again. Downloading continued from the saved position. The checksum matched and the model appeared in the library.";
  const guide = russian ? "MODEL-SERVER.ru.md#продолжите-загрузку" : "MODEL-SERVER.md#continue-a-download";
  const caption = russian ? "Панель перед продолжением загрузки" : "The dashboard before continuing";
  const image = `<figure class="fixes-preview"><img loading="lazy" width="298" height="${russian ? 400 : 353}" ` +
    `src="data:image/png;base64,${resumeImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="model-download-resume"><h3>${heading}</h3><div class="fixes-update">` +
    `<div>${chart}<p class="caption">${text} <a href="../docs/${guide}">${russian ? "Как продолжить" : "How to continue"}</a> · ` +
    `<a href="../docs/MODEL-DOWNLOAD-RESUME-RESULTS.json">${russian ? "Данные проверки" : "Verification data"}</a></p></div>${image}</div></section>`;
}

function measuredProfileResults(russian) {
  const language = russian ? "ru" : "en";
  const fmt = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const seconds = value => fmt.format(value / 1000) + (russian ? " с" : " s");
  const rate = value => fmt.format(value) + (russian ? " ток./с" : " tok/s");
  const elapsed = measuredProfile.median_wall_ms;
  const labels = [russian ? "Обычный" : "Standard", "N-gram"];
  const method = russian ? "Три точных ответа на настройку · Qwen3‑4B" : "Three matched answers per profile · Qwen3‑4B";
  const main = featurePlot(russian ? "Полный ответ на повторяющийся JSON" : "Complete response to repeated JSON", method,
    ["standard", "ngram"].map((name, index) => [labels[index], elapsed[name], seconds(elapsed[name])]), Math.max(...Object.values(elapsed)));
  const build = memoryModes.compiled_engine_comparison.median_tokens_per_second;
  const rates = [build.shipped["0+64"], build.native["0+64"]];
  const variants = russian ? ["Штатная", "Пересборка"] : ["Packaged", "Rebuilt"];
  const compileChart = featurePlot(russian ? "Генерация в двух сборках llama.cpp" : "Generation across two llama.cpp builds",
    russian ? "64 токена · шесть чередующихся пар · CPU" : "64 tokens · six alternating pairs · CPU",
    rates.map((value, index) => [variants[index], value, rate(value)]), Math.max(...rates));
  const heading = russian ? "Выберите настройку по замерам своей VM" : "Choose a profile using your VM’s measurements";
  const guide = russian ? "MODEL-SERVER.ru.md#используйте-настройки-по-своим-замерам" : "MODEL-SERVER.md#use-settings-measured-on-this-vm";
  const caption = russian ? "Панель подставляет проверенные значения в настройки" : "Load the measured values into the settings form";
  const text = russian
    ? "Панель сравнивает точные ответы на одно задание и подставляет настройки по запросу. Пересборку llama.cpp проверили отдельно. Генерация осталась на уровне штатного пакета, как и в опыте с большими страницами."
    : "The dashboard compares matched answers on the same workload and fills the measured settings when requested. The rebuilt llama.cpp generated at a rate close to the packaged engine. The private huge-page test also showed similar generation rates.";
  const image = `<figure class="fixes-preview"><img loading="lazy" width="324" height="${russian ? 231 : 183}" ` +
    `src="data:image/png;base64,${measuredProfileImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="model-profile-comparison"><h3>${heading}</h3><div class="preset-charts">` +
    `${main}${compileChart}</div><div class="fixes-update"><p class="caption">${text} <a href="../docs/${guide}">${russian ? "Настроить панель" : "Tune in the dashboard"}</a> · ` +
    `<a href="../docs/MODEL-CPU-MEMORY-MODES.json">${russian ? "Замеры сборки и памяти" : "Build and memory data"}</a></p>${image}</div></section>`;
}

function trainingLiveResults(russian) {
  const language = russian ? "ru" : "en";
  const fmt = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const report = trainingLive.trainer_report;
  const seconds = value => fmt.format(value / 1000) + (russian ? " с" : " s");
  const samples = [...trainingLive.live_counts].sort((a, b) => a.optimizer_steps - b.optimizer_steps);
  const stamps = [samples[0], samples[Math.floor(samples.length / 2)], samples.at(-1)];
  const chart = featurePlot(russian ? "Время оптимизатора по шагам" : "Optimizer time by training step",
    "Qwen2.5‑0.5B · 20 GiB · 4 vCPU", stamps.map(row => [
      (russian ? "Шаг " : "Step ") + row.optimizer_steps, row.optimizer_elapsed_ms, seconds(row.optimizer_elapsed_ms),
    ]), report.elapsed_ms);
  const heading = russian ? "Следите за дообучением в Studio" : "Follow LoRA training in Studio";
  const caption = russian ? "Этапы обучения из реального прогона" : "Recorded stages from the live training run";
  const text = russian
    ? `В гостевой VM обработано ${fmt.format(report.input_tokens)} входных токена за ${report.steps} шага. До обучения модель дала 3 точных ответа из 12, после загрузки адаптера — 10. Кадры показывают реальные этапы с сокращёнными паузами.`
    : `The guest processed ${fmt.format(report.input_tokens)} input tokens in ${report.steps} steps. Exact held-out answers went from 3 of 12 before training to 10 after the adapter reloaded. The replay shortens the wait between recorded screens.`;
  const guide = russian ? "CPU-TRAINING.md#следите-за-шагами-обучения-в-studio" : "CPU-TRAINING.en.md#follow-the-optimizer-in-studio";
  const movie = `<figure class="fixes-preview"><video id="studio-training-live-replay" preload="none" controls playsinline ` +
    `width="352" height="188" aria-label="${caption}" poster="data:image/png;base64,${trainingLiveImages[language]}">` +
    `<source id="studio-training-live-replay-source" type="video/mp4" src="data:video/mp4;base64,${trainingLiveMovies[language]}"></video>` +
    `<figcaption>${caption} · <a href="../docs/assets/studio-training-live.${language}.gif">GIF</a></figcaption></figure>`;
  return `<section class="feature-measurements" id="studio-training-live"><h3>${heading}</h3><div class="fixes-update">` +
    `<div>${chart}<p class="caption">${text} <a href="../docs/${guide}">${russian ? "Как повторить" : "Repeat the run"}</a> · ` +
    `<a href="../docs/STUDIO-TRAINING-LIVE-RESULTS.json">${russian ? "Данные прогона" : "Run receipt"}</a></p></div>${movie}</div></section>`;
}

function hubCapacityResults(russian) {
  const language = russian ? "ru" : "en";
  const width = new Intl.NumberFormat(language, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const memory = bytes => width.format(bytes / 2 ** 30) + (russian ? " ГиБ" : " GiB");
  const stats = hubCapacity.phone.find(row => row.language === language);
  const title = russian ? "Хватит ли памяти до загрузки модели?" : "Will the model fit before you download it?";
  const caption = russian ? "Реальная панель Model Server на телефоне" : "The live Model Server panel at phone width";
  const ctx = russian ? "Qwen3‑30B‑A3B Q4 · 32 768 токенов" : "Qwen3‑30B‑A3B Q4 · 32,768 context tokens";
  const figure = featurePlot(russian ? "Оценка RAM для запуска" : "Estimated RAM for activation", ctx,
    [ ["F16", stats.f16.estimated, memory(stats.f16.estimated)], ["Q8", stats.q8.estimated, memory(stats.q8.estimated)] ],
    stats.f16.estimated);
  const text = russian
    ? `Вставьте ссылку Hugging Face и выберите GGUF. Панель показывает место под файлы отдельно от рабочей памяти. Для Qwen3 кэш контекста оценили в ${memory(stats.f16.kv_bytes)} с F16 и ${memory(stats.q8.kv_bytes)} с Q8. У четырёхчастной Qwen3‑Coder‑Next панель показывает общий запас под контекст, общий расчёт составил ${memory(stats.coder_next.estimated)}.`
    : `Paste the Hugging Face link and choose a GGUF. The panel shows disk space separately from working memory. Qwen3’s context cache was estimated at ${memory(stats.f16.kv_bytes)} with F16 and ${memory(stats.q8.kv_bytes)} with Q8. For the four-part Qwen3‑Coder‑Next, the panel uses a general context allowance, for a ${memory(stats.coder_next.estimated)} total estimate.`;
  const guide = russian ? "MODEL-SERVER.ru.md#как-оценить-память-до-загрузки" : "MODEL-SERVER.md#compare-memory-before-downloading";
  const scope = russian
    ? "Проверили метаданные реальных файлов и экран панели. Для скорости и качества нужен отдельный запуск."
    : "The check covered real file metadata and the dashboard. Speed and quality need a separate model run.";
  const screen = hubCapacity.screens.find(item => item.file === `model-hub-capacity.${language}.png`);
  return `<section class="feature-measurements" id="model-hub-capacity" aria-labelledby="hub-capacity-title">` +
    `<h3 id="hub-capacity-title">${title}</h3><div class="fixes-update"><div><p>${text}</p>${figure}` +
    `<p class="caption">${scope} <a href="../docs/${guide}">${russian ? "Как проверить свою модель" : "Check your own model"}</a> · ` +
    `<a href="../docs/MODEL-HUB-CAPACITY-RESULTS.json">${russian ? "Исходные данные" : "Raw observations"}</a></p></div>` +
    `<figure class="fixes-preview"><img id="hub-capacity-preview" width="${screen.width}" height="${screen.height}" ` +
    `loading="lazy" src="data:image/png;base64,${hubCapacityImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure></div></section>`;
}

function sftCorpusMemoryResults(russian) {
  const title = russian ? "Когда своих примеров много" : "When you have many training examples";
  const stats = sftCorpusMemory.summary;
  const format = new Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 1 });
  const memory = value => format.format(value / 1024 ** 2) + (russian ? " МиБ" : " MiB");
  const values = [stats.list.peak_python_bytes.median, stats.index.peak_python_bytes.median];
  const plot = featurePlot(russian ? "Пик памяти Python при проверке JSONL" : "Peak Python allocation while checking JSONL",
    russian ? "12 000 синтетических строк · медианы 5 пар" : "12,000 synthetic lines · median of 5 pairs",
    [[russian ? "Список строк" : "List of rows", values[0], memory(values[0])],
     [russian ? "Индекс строк" : "Row index", values[1], memory(values[1])]], values[0]);
  const text = russian
    ? "Training VM запоминает позиции строк и читает нужную порцию с диска. Для оценки используются отдельные примеры. На графике память Python во время проверки файлов. Память весов и оптимизатора измеряется при обучении."
    : "Training VM stores row positions and reads the next batch from disk. Evaluation uses a separate set of examples. The chart covers Python allocations during file validation. Model and optimizer memory is measured during training.";
  const count = indexedTraining.qemu.heldout_after.generation_exact;
  const total = indexedTraining.qemu.heldout_after.generation_examples;
  const recorded = russian ? `В полном прогоне с 20 ГиБ адаптер совпал на хосте и в KVM. После обучения он дал ${count}/${total} точных ответов.`
    : `In the complete 20 GiB run, host and KVM adapters matched. The trained adapter gave ${count}/${total} exact answers.`;
  const guide = russian ? "CPU-TRAINING.md#как-training-vm-читает-jsonl" : "CPU-TRAINING.en.md#how-jsonl-is-read-during-training";
  return `<section class="measured-workload" id="sft-corpus-memory" aria-labelledby="sft-corpus-memory-title">` +
    `<h3 id="sft-corpus-memory-title">${title}</h3><div class="fixes-update"><div><p>${text}</p>` +
    `<p class="caption"><a href="../docs/${guide}">${russian ? "Как подготовить свои примеры" : "Prepare your own examples"}</a> · ` +
    `<a href="../docs/SFT-CORPUS-MEMORY-RESULTS.json">${russian ? "Замеры памяти" : "Memory tests"}</a></p>` +
    `<p class="caption">${recorded} <a href="../docs/SFT-INDEXED-TRAINING-RESULTS.json">${russian ? "Проверка обучения" : "Training proof"}</a></p></div>${plot}</div></section>`;
}

function releaseInventory(russian) {
  const title = russian ? "Что входит в выпуск" : "What comes in the release";
  const explanation = russian
    ? "В перечне CycloneDX указаны версии и хеши библиотек MCP и CPU LoRA, инструментов сборки, браузерных тестов и llama.cpp. Проверка в Linux включала 28 пакетов MCP и 47 пакетов обучения. Офлайн-установка выполнила навык MCP, а копия файла с изменёнными байтами была отклонена."
    : "The CycloneDX inventory lists published versions and hashes for MCP, CPU LoRA, the showcase build, browser tests, and llama.cpp. We verified 28 MCP wheels and 47 training wheels. The offline installation ran an MCP skill and rejected a test copy with changed bytes.";
  const guide = russian ? "RELEASING.md#как-собрать-и-проверить-выпуск-по-тегу" : "RELEASING.en.md#rebuild-and-verify-a-tagged-release";
  const written = russian
    ? "Git-тег связывает ZIP со Studio, загрузочный ISO и отчёт с одним коммитом. В отчёте видно, открылась ли Studio из архива и восстановились ли данные Robot X после повторной загрузки с того же диска."
    : "The Git tag ties the Studio ZIP, bootable ISO and verification report to one commit. The report shows whether Studio opened from the archive and Robot X recovered its saved state on the same disk.";
  const url = `https://github.com/ZoriyAI/Robot-System/releases/download/${release}`;
  return `<section class="block" id="release-inventory"><div class="wrap"><div class="section-head"><h2>${title}</h2>` +
    `<p>${written}</p><p>${explanation}</p></div><p class="caption"><a href="${url}/SHA256SUMS">SHA-256</a> · ` +
    `<a href="${url}/PREVIEW-VERIFICATION.json">${russian ? "Отчёт о сборке и запуске" : "Build and boot report"}</a> · ` +
    `<a href="${url}/Robot-System.cdx.json">${russian ? "Скачать перечень SBOM" : "Download the SBOM"}</a> · ` +
    `<a href="../docs/${guide}">${russian ? "Повторить сборку" : "Rebuild from the Git tag"}</a> · ` +
    `<a href="${russian ? "../docs/CONTRIBUTING.ru.md#первый-pull-request" : "https://github.com/ZoriyAI/Robot-System/blob/main/CONTRIBUTING.md#first-pull-request"}">${russian ? "Первый pull request" : "First pull request"}</a> · ` +
    `<a href="../docs/DEPENDENCY-INTEGRITY-RESULTS.json">${russian ? "Проверка зависимостей" : "Dependency verification"}</a></p></div></section>`;
}

function clientQueueResults(russian) {
  const language = russian ? "ru" : "en";
  const fmt = new Intl.NumberFormat(language, { maximumFractionDigits: 1 });
  const unit = russian ? " с" : " s";
  const batch = queueLab.llama_cpp_multi_client;
  const exact = batch.observations.reduce((total, wave) => total + wave.exact, 0);
  const data = Object.entries(batch.whole_wave_summary).map(([slot, row]) => [
    russian ? `Слотов движка: ${slot}` : `Engine slots: ${slot}`, row.batch_ms, fmt.format(row.batch_ms / 1000) + unit,
  ]);
  const chart = featurePlot(russian ? "Сколько заняли все четыре запроса" : "Time to finish all four requests",
    russian ? "Qwen3‑4B · 32 ГиБ · 4 vCPU · медианы трёх серий" : "Qwen3‑4B · 32 GiB · 4 vCPUs · medians of three waves",
    data, Math.max(...data.map(([, value]) => value)));
  const wait = queueLab.gateway.result.rows.find(row => row.outcome === "completed" && row.queue_ms > 0);
  const heading = russian ? "Когда два клиента используют одну модель" : "When two clients use one model";
  const explanation = russian
    ? `В отдельном замере совпали все ${exact} ответов. Четыре слота сократили время всей группы примерно на пять секунд. В Model Server один запрос выполняется, ещё один может ждать до 12 секунд. На тестовой VM второй запрос дождался своей очереди за ${fmt.format(wait.queue_ms / 1000)} с и вернул точный JSON. Если место занято, клиент получает 429 с указанием паузы перед повтором.`
    : `All ${exact} answers in the separate slot experiment were exact. Four slots saved around five seconds for the entire group. Model Server runs one request and lets one more wait up to 12 seconds. On the test VM, the second request waited ${fmt.format(wait.queue_ms / 1000)} s and returned the exact JSON. Further requests receive 429 with a retry interval.`;
  const guide = russian ? "MODEL-SERVER.ru.md#если-клиент-ждёт-своей-очереди" : "MODEL-SERVER.md#when-a-client-waits-for-its-turn";
  const caption = russian ? "Сводка запросов с телефона" : "Request history on a phone";
  const image = `<figure class="fixes-preview"><img id="model-client-wait-preview" loading="lazy" width="324" height="500" ` +
    `src="data:image/png;base64,${queueImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure>`;
  return `<section class="feature-measurements" id="model-client-queue"><h3>${heading}</h3><div class="fixes-update">` +
    `<div>${chart}<p class="caption">${explanation} <a href="../docs/${guide}">${russian ? "Как читать замеры" : "How to read the timings"}</a> · ` +
    `<a href="../docs/MODEL-CLIENT-QUEUE-RESULTS.json">${russian ? "Данные проверок" : "Test data"}</a></p></div>${image}</div></section>`;
}

function modelThreadComparison(russian, definitions) {
  const label = (en, ru) => russian ? ru : en;
  const format = new Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 1 });
  const units = label("tok/s", "ток./с");
  const colors = ["#78e1d2", "#f6ba80", "#a3bfff"];
  const threadCounts = [...new Set(comparison.models.flatMap(model => model.bench.map(row => row.threads)))].sort((a, b) => a - b);
  const threads = threadCounts.map((count, index) => ({
    count,
    label: label(count + " threads", count + (count === 4 ? " потока" : " потоков")),
    color: colors[index % colors.length],
  }));
  const data = {
    models: comparison.models.map(model => model.name),
    units,
    threads,
    metrics: definitions.map(([title, id, tokens]) => ({
      id,
      label: title + " · " + tokens + label(" tokens", " токенов"),
      values: Object.fromEntries(threads.map(({count}) => [count, comparison.models.map(model =>
        model.bench.find(row => row.threads === count && row[id] === tokens)?.avg_tok_s ?? null)])),
    })),
  };
  const sourceRows = data.metrics.map(metric => '<h4>' + escapeMarkup(metric.label) + '</h4><dl>' +
    data.models.map((name, index) => '<dt>' + escapeMarkup(name) + '</dt><dd>' +
      threads.map(({count, label: thread}) => {
        const value = metric.values[count][index];
        return thread + ' · ' + (value === null ? label("unmeasured", "не измеряли") : format.format(value) + ' ' + units);
      }).join(' / ') + '</dd>').join('') + '</dl>').join('');
  const options = data.metrics.map(metric => '<option value="' + metric.id + '">' + escapeMarkup(metric.label) +
    '</option>').join('');
  const legend = threads.map(thread => '<span><i aria-hidden="true" style="background:' + thread.color + '"></i>' +
    thread.label + '</span>').join('');
  const payload = JSON.stringify(data).replaceAll("<", "\\u003c");
  return '<details class="model-thread-comparison" data-model-thread-comparison id="model-thread-comparison">' +
    '<summary>' + label("Compare measured thread counts", "Сравнить число потоков") + '</summary>' +
    '<div data-comparison-panel hidden><label>' + label("Measurement", "Показатель") +
    ' <select>' + options + '</select></label><p class="comparison-legend">' + legend + '</p>' +
    '<div class="comparison-canvas"><canvas role="img" aria-label="' + escapeMarkup(data.metrics[0].label) +
    '" aria-describedby="model-comparison-source"></canvas></div></div>' +
    '<details id="model-comparison-source"><summary>' + label("Numbers for every model", "Числа по каждой модели") +
    '</summary>' + sourceRows + '</details>' +
    '<script type="application/json" data-comparison-data>' + payload + '</script></details>';
}

function modelBenchmarks(russian) {
  const format = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 1 });
  const units = russian ? "ток./с" : "tok/s";
  const definitions = [
    [russian ? "Обработка промпта" : "Prompt processing", "prompt_tokens", comparison.prompt_tokens],
    [russian ? "Генерация ответа" : "Text generation", "generation_tokens", comparison.generation_tokens],
  ];
  const plots = definitions.map(([title, key, length]) => {
    const rates = comparison.models.map(model => {
      const trial = model.bench.find(row => row.threads === comparison.chart_threads && row[key] === length);
      if (!Number.isFinite(trial?.avg_tok_s) || trial.avg_tok_s <= 0) {
        throw new Error(`Missing measured rate for ${model.name}: ${key}`);
      }
      return [model.name, trial.avg_tok_s];
    });
    if (!rates.length) throw new Error("At least one verified model measurement is required");
    const max = Math.max(...rates.map(([, rate]) => rate));
    const items = rates.map(([model, rate]) => {
      const label = model.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
      return `<li><span>${label}</span><b>${format.format(rate)} ${units}</b><i aria-hidden="true" style="--value:${(100 * rate / max).toFixed(2)}%"></i></li>`;
    }).join("");
    return `<figure class="bench"><figcaption><strong>${title}</strong><small>${length} ${russian ? "токенов" : "tokens"}</small></figcaption><ul>${items}</ul></figure>`;
  }).join("");
  const machine = comparison.environment;
  const ramBacked = machine.weights_storage === "guest tmpfs";
  const context = russian
    ? `Локальный QEMU/KVM · ${machine.ram_gib} ГиБ · ${machine.vcpus} vCPU · ${machine.cpu} · llama.cpp ${machine.llama_cpp}. ${ramBacked ? "CPU, веса в RAM." : "CPU, малый тест связки."} ${comparison.chart_threads} потоков, среднее по ${comparison.repetitions} прогонам.`
    : `Local QEMU/KVM · ${machine.ram_gib} GiB · ${machine.vcpus} vCPUs · ${machine.cpu} · llama.cpp ${machine.llama_cpp}. ${ramBacked ? "CPU with RAM-backed weights." : "CPU transport fixture."} ${comparison.chart_threads} threads, mean of ${comparison.repetitions} runs.`;
  const timings = comparison.models.filter(model => model.serving);
  const seconds = russian ? "с" : "s";
  const timingLabel = russian ? "Начало короткого ответа" : "First short response";
  const timingRows = timings.map(model => {
    const label = model.name.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
    return `<li><strong>${label}</strong><span>${timingLabel} · ${format.format(model.serving.median_first_content_s)} ${seconds}</span></li>`;
  }).join("");
  const timing = timingRows ? `<ul class="model-server-latency">${timingRows}</ul>` : "";
  const timedOut = comparison.models.find(model => model.opencode?.timeout && model.opencode.server_prompt_tokens);
  let agent = "";
  if (timedOut) {
    const trial = timedOut.opencode;
    const limit = format.format(Math.floor(trial.elapsed_s));
    const statement = russian
      ? `В тесте OpenCode движок обработал ${format.format(trial.server_prompt_tokens)} токенов входа за ${format.format(trial.server_prefill_s)} с. Задача с изменением файла достигла лимита в ${limit} с.`
      : `In the OpenCode test, processing ${format.format(trial.server_prompt_tokens)} input tokens took ${format.format(trial.server_prefill_s)} s. The file-editing task reached its ${limit} s limit.`;
    agent = `<p class="model-server-note">${statement}</p>`;
  }
  const repeated = modelLab.beta_5.repeated_json.summary;
  const variants = [
    [russian ? "Обычная генерация" : "Standard decoding", repeated.standard],
    [russian ? "Генерация N-gram" : "N-gram decoding", repeated.ngram],
  ];
  const maxRate = Math.max(...variants.map(([, run]) => run.managed_generation_tps_median));
  const exactRates = new Intl.NumberFormat(russian ? "ru-RU" : "en-US", { maximumFractionDigits: 2 });
  const speedRows = variants.map(([label, run]) => {
    const rate = run.managed_generation_tps_median;
    return `<li><span>${label}</span><b>${exactRates.format(rate)} ${units}</b><i aria-hidden="true" style="--value:${(100 * rate / maxRate).toFixed(2)}%"></i></li>`;
  }).join("");
  const caption = russian ? "Qwen3‑4B · ускорение повторяющегося JSON" : "Qwen3‑4B · faster repeated JSON";
  const machineLabel = russian ? "32 ГиБ · 4 vCPU" : "32 GiB · 4 vCPUs";
  const sampleCount = variants.reduce((total, [, run]) => total + run.trials, 0);
  const exactCount = variants.reduce((total, [, run]) => total + run.exact_count, 0);
  const quality = russian ? `Совпало с эталоном: ${exactCount} из ${sampleCount} ответов.`
    : `${exactCount} of ${sampleCount} responses matched the expected JSON.`;
  const speedPlot = `<figure class="bench model-server-speed"><figcaption><strong>${caption}</strong><small>${machineLabel}</small></figcaption><ul>${speedRows}</ul><p class="model-server-note">${quality}</p></figure>`;
  return `<div class="model-server-plots">${plots}</div>${modelThreadComparison(russian, definitions)}<p class="model-server-note">${context}</p>${speedPlot}${timing}${agent}`;
}

function pendingChecklistResults(russian) {
  const language = russian ? "ru" : "en";
  const data = pendingChecklist.browser;
  const title = russian ? "Какие задачи осталось выполнить" : "See the tasks that still need attention";
  const explanation = russian
    ? `В рабочем месте Studio можно скрыть выполненные пункты. В проверке из ${data.start} задач остались ${data.remaining_after_one} после первой отметки. После перезапуска все отметки сохранились, а новая задача получила номер #${data.first_new_pending}. В консоли та же выборка доступна командой <code>checklist pending</code>.`
    : `Studio can hide completed items. We started with ${data.start} tasks and saw ${data.remaining_after_one} after marking one complete. The marks survived a restart, and the next new task had ID #${data.first_new_pending}. Use <code>checklist pending</code> for the same view in the console.`;
  const shutdown = russian
    ? "Исправили завершение Studio по SIGTERM. После сигнала гость закрывается через штатный обработчик, сохранённый журнал остаётся на диске."
    : "Studio uses its normal shutdown handler on SIGTERM. The guest closes and the saved journal remains on disk.";
  const caption = russian ? "Только незавершённые пункты в Studio после перезапуска" : "Unfinished tasks in Studio during the real guest test";
  const guide = russian ? "STUDIO.md#чек-лист-без-выполненных-пунктов" : "STUDIO.en.md#filter-unfinished-tasks";
  return `<section class="feature-measurements" id="robot-x-pending"><h3>${title}</h3><div class="fixes-update">` +
    `<div><p>${explanation}</p><p>${shutdown}</p><p class="caption"><a href="../docs/${guide}">${russian ? "Как открыть фильтр" : "How to use the filter"}</a> · ` +
    `<a href="../docs/ROBOT-X-PENDING-RESULTS.json">${russian ? "Данные проверки" : "Verification data"}</a></p></div>` +
    `<figure class="fixes-preview"><img id="robot-x-pending-preview" width="390" height="844" loading="lazy" ` +
    `src="data:image/png;base64,${pendingChecklistImages[language]}" alt="${caption}"><figcaption>${caption}</figcaption></figure></div></section>`;
}

function agentResults(russian) {
  const language = russian ? "ru" : "en";
  const format = new Intl.NumberFormat(language, { maximumFractionDigits: 2 });
  const seconds = value => format.format(value) + (russian ? " с" : " s");
  const names = {luna:"Codex Luna", opencode:"OpenCode · Huihui Qwen3.5 9B"};
  const rows = agentReplay.parallel.results.map(run => {
    const score = run.independent;
    const state = run.changed ? seconds(run.whole_task_s)
      : (russian ? `Лимит ${seconds(run.whole_task_s)} · без правки` : `${seconds(run.whole_task_s)} limit · file unchanged`);
    return `<li><strong>${names[run.label]}</strong><span>${state}</span><b>${score.passed}/${score.total}</b></li>`;
  }).join("");
  const title = russian ? "Два агента и один журнал камеры" : "Two agents, one camera journal";
  const guide = russian ? "MODEL-SERVER-DESIGN.ru.md#повторная-проверка-агентов" : "MODEL-SERVER-DESIGN.md#recent-agent-retest";
  const caption = russian
    ? "Одинаковые исходники и задание. Каждую папку проверили после завершения агентов. Паузы в записи сокращены."
    : "Both agents had identical starting files and instructions. Each folder was graded after its session ended. The replay condenses pauses.";
  const video = `<figure class="studio-preview model-server-preview"><video id="agent-journal-replay" width="1120" height="636" ` +
    `controls playsinline preload="none" poster="data:image/png;base64,${agentReplayImages[language]}" aria-label="${title}">` +
    `<source id="agent-journal-replay-source" type="video/mp4" src="data:video/mp4;base64,${agentReplayMovies[language]}"></video>` +
    `<figcaption>${caption}</figcaption></figure>`;
  return `<section class="agent-results" id="agent-comparison" aria-labelledby="agent-results-title"><h3 id="agent-results-title">${title}</h3>` +
    `<ul>${rows}</ul>${video}<p class="caption"><a href="../docs/assets/agent-journal-replay.${language}.gif">${russian ? "Скачать GIF" : "Download the GIF"}</a> · ` +
    `<a href="../docs/${guide}">${russian ? "Условия и выводы" : "Method and findings"}</a> · ` +
    `<a href="../docs/AGENT-JOURNAL-REPLAY-RESULTS.json">${russian ? "Время и оценки" : "Timings and scores"}</a></p></section>`;
}

function serverPanel(russian) {
  const lang = russian ? "ru" : "en";
  const title = russian ? "Настройка Model Server в панели" : "Set up Model Server in the dashboard";
  const steps = russian ? ["Выберите модель в библиотеке.", "Сверьте оценку RAM и лимит VM.",
    "Примените настройки к активной модели.", "Измерьте скорость и проверьте ответ.",
    "Возьмите конфигурацию для подключения OpenCode."]
    : ["Choose a model from the library.", "Check estimated RAM against the VM budget.",
      "Apply the settings to the active model.", "Measure the speed and check the answer.",
      "Copy the OpenCode connection settings."];
  return `<section class="server-panel" id="model-server-panel" aria-labelledby="server-panel-title">` +
    `<div><h3 id="server-panel-title">${title}</h3><p>${russian ? "Запись с рабочего сервера Qwen3‑4B в VM с 32 ГиБ. В обоих языках эталонный запрос завершился точным ответом." : "Recorded from a live Qwen3‑4B server in a 32 GiB VM. The reference task returned the exact result in both languages."}</p>` +
    `<ol>${steps.map(step => `<li>${step}</li>`).join("")}</ol>` +
    `<p class="caption"><a href="../docs/assets/model-server-panel.${lang}.gif">${russian ? "Запись в GIF" : "GIF recording"}</a> · ` +
    `<a href="../docs/MODEL-SERVER-PANEL-RESULTS.json">${russian ? "Результаты проверки" : "Verification data"}</a></p></div>` +
    `<figure class="studio-preview"><video id="model-server-panel-video" width="520" height="1040" controls playsinline preload="none" aria-label="${title}" ` +
    `poster="data:image/png;base64,${serverPanelImages[lang]}">` +
    `<source id="model-server-panel-source" type="video/mp4" src="data:video/mp4;base64,${serverPanelMovies[lang]}"></video></figure></section>`;
}

function prefillMicrobatchResults(russian) {
  const format = new Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 2 });
  const number = (value) => format.format(value);
  const rates = russian ? "ток./с" : "tok/s";
  const seconds = russian ? "с" : "s";
  const plots = Object.entries(prefillMicrobatch.summary_min_median_max).map(([task, values]) => {
    const peak = Math.max(...Object.values(values).map(row => row.wall_ms[1]));
    const input = prefillMicrobatch.samples.find(sample => sample.task === task).input_tokens;
    const bars = Object.entries(values).map(([size, row]) => {
      const [low, time, high] = row.wall_ms;
      const title = russian ? `Диапазон ${number(low / 1000)}–${number(high / 1000)} ${seconds}`
        : `Range ${number(low / 1000)}–${number(high / 1000)} ${seconds}`;
      const speeds = russian ? `Вход ${number(row.prompt_tokens_per_second[1])}, ответ ${number(row.generation_tokens_per_second[1])} ${rates}`
        : `Input ${number(row.prompt_tokens_per_second[1])}, output ${number(row.generation_tokens_per_second[1])} ${rates}`;
      return `<li title="${title}"><span><code>--ubatch-size ${size}</code></span><b>${number(time / 1000)} ${seconds}</b>` +
        `<i aria-hidden="true" style="--value:${100 * time / peak}%"></i><small>${speeds}</small></li>`;
    }).join("");
    return `<figure class="bench"><figcaption><strong>${russian ? `Поиск по ${task.split("-")[0]} записям` : `${task.split("-")[0]}-record lookup`}</strong>` +
      `<small>${number(input)} ${russian ? "входных токенов" : "input tokens"}</small></figcaption><ul>${bars}</ul></figure>`;
  }).join("");
  return `<section class="measured-workload" id="model-prefill-microbatch" aria-labelledby="prefill-microbatch-title">` +
    `<h3 id="prefill-microbatch-title">${russian ? "Размер порции при чтении длинного запроса" : "Physical batch size for long prompts"}</h3>` +
    `<p>${russian ? "Qwen3‑4B, 32 ГиБ, 4 vCPU, по пять повторов на настройку и задачу. Полоса показывает медианное время всего ответа. При 1024 токенах медианы оказались ниже, но диапазоны пересекаются. Все 40 ответов точные." : "Qwen3‑4B, 32 GiB, 4 vCPUs, five repetitions per setting and task. The bars show median end-to-end time. The medians were lower at 1,024 tokens, with overlapping ranges. All 40 replies were exact."}</p>` +
    `<div class="model-server-plots">${plots}</div><p class="caption"><a href="../docs/MODEL-PREFILL-MICROBATCH-RESULTS.json">${russian ? "Все скорости, время и пиковая память" : "All rates, times and peak memory"}</a></p></section>`;
}

function intentAuditResults(russian) {
  const f = new Intl.NumberFormat(russian ? "ru" : "en", { maximumFractionDigits: 2 });
  const {summary, successful_pairs: pairs, seeds} = intentAudit.comparison;
  const rows = [
    [russian ? "Шаги оптимизатора" : "Optimizer time", "training_seconds", russian ? "с" : "s"],
    [russian ? "Пик памяти процесса" : "Peak process memory", "rss_gib", russian ? "ГиБ" : "GiB"],
  ].map(([label, key, units]) => {
    const max = Math.max(summary.baseline[key].median, summary.candidate[key].median);
    const bars = [[4, summary.baseline[key]], [2, summary.candidate[key]]].map(([size, data]) =>
      `<li><span>${russian ? `По ${size} примера` : `${size} examples at once`}</span><b>${f.format(data.median)} ${units}</b>` +
      `<i aria-hidden="true" style="--value:${100 * data.median / max}%"></i>` +
      `<small>${russian ? "Диапазон" : "Range"} ${f.format(data.min)}–${f.format(data.max)} ${units}</small></li>`).join("");
    return `<figure class="bench"><figcaption><strong>${label}</strong></figcaption><ul>${bars}</ul></figure>`;
  }).join("");
  const scored = intentAudit.lora.filter(run => run.result === "pass");
  const baseline = scored.map(run => run.heldout_before.correct);
  const adapted = scored.map(run => run.heldout_after.correct);
  const total = scored[0].heldout_before.total;
  const results = russian ? `Базовая модель верно ответила на ${Math.min(...baseline)} из ${total} запросов. После повторной загрузки адаптера получено ${Math.min(...adapted)}–${Math.max(...adapted)} из ${total}. Числа относятся к синтетическим запросам для четырёх команд.`
    : `The base model got ${Math.min(...baseline)} of ${total} right. Reloaded adapters scored ${Math.min(...adapted)}–${Math.max(...adapted)} of ${total}. The sample covers synthetic requests for four operator intents.`;
  const title = russian ? "200 запросов для проверки дообучения" : "200 requests to evaluate training";
  const intro = russian ? `Qwen2.5‑0.5B, 32 ГиБ, 4 vCPU. ${pairs} чередующихся пар, три начальных числа (${seeds.join(", ")}). В каждом шаге оптимизатор видит четыре примера. Меняется число примеров, которые обрабатываются одновременно.`
    : `Qwen2.5‑0.5B, 32 GiB, 4 vCPUs. ${pairs} alternating pairs and three seeds (${seeds.join(", ")}). Every optimizer step uses four examples. The comparison changes how many it processes at once.`;
  return `<section class="measured-workload" id="intent-audit-results" aria-labelledby="intent-audit-title"><h3 id="intent-audit-title">${title}</h3>` +
    `<p>${intro}</p><div class="model-server-plots">${rows}</div><p>${results}</p>` +
    `<p class="caption"><a href="../docs/CPU-INTENT-AUDIT-RESULTS.json">${russian ? "Все прогоны, оценки по языкам и методика" : "All runs, scores by language, and method"}</a></p></section>`;
}

function largerTrainingResults(russian) {
  const format = new Intl.NumberFormat(russian ? "ru" : "en", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const variants = [largerTraining.summary.baseline, largerTraining.summary.candidate];
  const labels = russian ? ["Четыре примера сразу", "Два примера сразу"] : ["Four examples at once", "Two examples at once"];
  const setup = russian ? "Qwen2.5‑1.5B · 32 ГиБ · 4 vCPU" : "Qwen2.5‑1.5B · 32 GiB · 4 vCPUs";
  const charts = [
    [russian ? "Пик памяти процесса" : "Peak process RSS", "rss_gib", russian ? " ГиБ" : " GiB"],
    [russian ? "Время шагов оптимизатора" : "Optimizer time", "training_seconds", russian ? " с" : " s"],
  ].map(([title, key, unit]) => {
    const rows = variants.map((value, index) => [labels[index], value[key].median, format.format(value[key].median) + unit]);
    return featurePlot(title, setup, rows, Math.max(...variants.map(value => value[key].median)));
  }).join("");
  const heading = russian ? "Как размер порции влияет на дообучение 1.5B" : "How batch size affects 1.5B CPU training";
  const outcome = russian
    ? "Пять чередующихся пар, три начальных числа. Число верных ответов совпало в каждой паре, медиана 178 из 200. Два примера за раз уменьшали пик памяти. В четырёх парах оптимизатор работал дольше, в одной быстрее."
    : "Five alternating pairs and three seeds. The correctness count matched in each pair, with a median of 178 out of 200. Processing two examples at a time used less peak memory. The optimizer took longer in four pairs and less time in one.";
  return `<section class="measured-workload" id="cpu-lora-15b-comparison"><h3>${heading}</h3><div class="model-server-plots">${charts}</div>` +
    `<p>${outcome}</p><p class="caption"><a href="../docs/CPU-LORA-15B-PAIRED-RUNS.json">${russian ? "Все прогоны" : "All runs"}</a> · ` +
    `<a href="../docs/CPU-LORA-15B-PAIRED-SUMMARY.json">${russian ? "Медианы и диапазоны" : "Medians and ranges"}</a></p></section>`;
}

function demonstrationIndex(language) {
  const russian = language === "ru";
  const title = russian ? "Все GIF" : "All GIFs";
  const links = demonstrations.map(({id, [language]: label}) =>
    `<li><a href="../docs/assets/${id}.${language}.gif">${label}</a></li>`).join("");
  return `<section class="feature-measurements" id="demo-gifs" aria-labelledby="demo-gifs-title">` +
    `<h3 id="demo-gifs-title">${title}</h3><ul class="demo-gif-links">${links}</ul></section>`;
}

for (const [filename, page, russian] of [["complete.html", englishPage(template), false], ["complete.ru.html", template, true]]) {
  const language = russian ? "ru" : "en";
  const localized = page.replace(/href="\.\.\/docs\/assets\/([a-z0-9-]+)\.gif"/g,
    (_, stem) => `href="../docs/assets/${stem}.${language}.gif"`);
  const localizedHero = russian ? localized : localized.replace("studio-showcase.webp", "studio-showcase.en.webp");
  const withMedia = assets.reduce((html, [asset, media]) => html.replaceAll(asset, media), localizedHero);
  const standalone = withMedia
    .replace('<link rel="stylesheet" href="style.css">', () => `<style>\n${css}</style>`)
    .replace('<div data-user-problems></div>', () => userProblems(russian))
    .replace('<div data-demo-gifs></div>', () => demonstrationIndex(language))
    .replace('<div data-mcp-doctor></div>', () => mcpDoctorResults(russian))
    .replace('<div data-native-training></div>', () => nativeTrainingResults(russian))
    .replace('<div data-cpu-presets></div>', () => cpuPresetResults(russian))
    .replace('<div data-warm-prefix></div>', () => warmPrefixResults(russian))
    .replace('<div data-model-repack></div>', () => repackResults(russian))
    .replace('<div data-model-hub-capacity></div>', () => hubCapacityResults(russian))
    .replace('<div data-model-ram-planner></div>', () => kvPlannerResults(russian) + contextFitResults(russian))
    .replace('<div data-model-client-traffic></div>', () => clientTrafficResults(russian) + cpuToolTask(russian))
    .replace('<div data-model-client-wait></div>', () => clientQueueResults(russian))
    .replace('<div data-model-download-resume></div>', () => downloadResumeResults(russian))
    .replace('<div data-measured-model-profile></div>', () => measuredProfileResults(russian))
    .replace('<div data-model-server-recording></div>', () => serverPanel(russian))
    .replace('<div data-large-cpu-models></div>', () => largeCpuModelResults(russian) + largeCpuTuningResults(russian))
    .replace('<div data-model-cluster></div>', () => modelClusterPreview(russian))
    .replace('<div data-prefill-microbatch></div>', () => prefillMicrobatchResults(russian))
    .replace('<div data-model-benchmark></div>', () => modelBenchmarks(russian))
    .replace('<div data-agent-results></div>', () => agentResults(russian))
    .replace('<div data-pending-checklist></div>', () => pendingChecklistResults(russian))
    .replace('<div data-robot-response></div>', () => robotResponseMeasurements(russian))
    .replace('<div data-robot-paired></div>', () => pairedRobotMeasurements(russian))
    .replace('<div data-robot-sata></div>', () => sataLabResults(russian))
    .replace('<div data-robot-journal-backends></div>', () => journalBackendResults(russian))
    .replace('<div data-ubuntu-startup></div>', () => ubuntuStartupResults(russian))
    .replace('<div data-studio-startup></div>', () => studioStartupResults(russian))
    .replace('<div data-studio-mcp-node></div>', () => studioMCPNodeCase(russian))
    .replace('<div data-studio-service-node></div>', () => studioServiceNodeCase(russian))
    .replace('<div data-studio-agent-schedule></div>', () => studioAgentScheduleCase(russian))
    .replace('<div data-studio-agent-activity></div>', () => studioAgentActivityCase(russian))
    .replace('<div data-team-mcp></div>', () => teamMCPCase(russian))
    .replace('<div data-studio-team-plan></div>', () => studioTeamPlanCase(russian))
    .replace('<div data-studio-team-memory></div>', () => studioTeamMemoryCase(russian))
    .replace('<div data-studio-agent-node></div>', () => studioAgentNodeCase(russian))
    .replace('<div data-team-productivity></div>', () => teamProductivityCase(russian))
    .replace('<div data-studio-team-status></div>', () => studioTeamStatusCase(russian))
    .replace('<div data-studio-github-evidence></div>', () => studioGithubEvidenceCase(russian))
    .replace('<div data-studio-agent-capacity></div>', () => studioAgentCapacityCase(russian))
    .replace('<div data-studio-shared-attempt></div>', () => studioSharedAttemptCase(russian))
    .replace('<div data-studio-attempt-metrics></div>', () => studioAttemptMetricsCase(russian))
    .replace('<div data-studio-lease-recovery></div>', () => studioLeaseRecoveryCase(russian))
    .replace('<div data-studio-named-worker></div>', () => studioNamedWorkerCase(russian))
    .replace('<div data-studio-team-connection></div>', () => studioTeamConnectionCase(russian))
    .replace('<div data-team-mail></div>', () => teamMailCase(russian))
    .replace('<div data-studio-cloud-review></div>', () => studioCloudReviewCase(russian))
    .replace('<div data-studio-cloud-task-token></div>', () => studioCloudTaskTokenCase(russian))
    .replace('<div data-cluster-readiness></div>', () => clusterReadinessCase(russian))
    .replace('<div data-shared-model-workers></div>', () => sharedModelWorkers(russian))
    .replace('<div data-studio-service-network></div>', () => studioServiceNetwork(russian))
    .replace('<div data-studio-outside-review-bot></div>', () => studioOutsideReviewBot(russian))
    .replace('<div data-studio-signed-invitation></div>', () => studioSignedInvitationCase(russian))
    .replace('<div data-studio-cloud-proposals></div>', () => studioCloudProposalCase(russian))
    .replace('<div data-studio-training-package></div>', () => studioTrainingPackage(russian))
    .replace('<div data-sft-results></div>', () => ownCorpusResults(russian))
    .replace('<div data-sft-corpus-memory></div>', () => sftCorpusMemoryResults(russian))
    .replace('<div data-training-eval></div>', () => trainingEvaluationResults(russian))
    .replace('<div data-intent-audit></div>', () => intentAuditResults(russian) + largerTrainingResults(russian))
    .replace('<div data-training-live></div>', () => trainingLiveResults(russian))
    .replace('<div data-release-inventory></div>', () => releaseInventory(russian))
    .replace('<div data-lora-results></div>', () => loraMeasurements(russian))
    .replace('<div data-model-memory></div>', () => modelMemoryResults(russian))
    .replace('<div data-activation-results></div>', () => modelActivationResults(russian))
    .replace('href="favicon.ico"', `href="data:image/x-icon;base64,${icon}"`)
    .replace('  <script defer src="motion-app.js"></script>\n', "")
    .replace("</body>", () => `<script>\n${script}</script>\n</body>\n<!--\n${notices.join("\n\n")}\n-->`);
  if (standalone === page || /<script[^>]+src=/.test(standalone) || /(?:src|srcset|poster)="..\/docs\/assets\//.test(standalone)) {
    throw new Error("Presentation assets were not embedded");
  }
  await writeFile(new URL(filename, import.meta.url), standalone);
}
