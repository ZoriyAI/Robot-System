(() => {
  const panel = byId("team-memory");
  const start = byId("team-memory-start");
  const stop = byId("team-memory-stop");
  const check = byId("team-memory-check");
  const write = byId("team-memory-publish");
  const read = byId("team-memory-read");
  const resultPanel = byId("team-memory-result");
  const inputErrors = new Set(["teamMemoryTitleInvalid", "teamMemoryNoteInvalid", "teamMemoryReferenceInvalid"]);
  let state = null;
  let receipt = null;
  let status = "";
  let busy = false;

  function render() {
    const running = state?.running === true;
    start.hidden = running;
    start.disabled = busy || state === null;
    stop.hidden = !running;
    stop.disabled = busy;
    check.disabled = busy;
    byId("team-memory-workspace").hidden = !running;
    for (const form of [write, read]) form.querySelector("button").disabled = busy;
    byId("team-memory-guide").href = "https://github.com/ZoriyAI/Robot-System/blob/main/docs/" +
      (studioLanguage === "ru" ? "TEAM-MEMORY.md" : "TEAM-MEMORY.en.md");
    text("team-memory-port", running ? state.port : "");
    text("team-memory-status", status ? t(status) : "");
    resultPanel.hidden = !receipt;
    if (receipt) {
      text("team-memory-result-title", receipt.title);
      text("team-memory-result-reference", receipt.reference);
      text("team-memory-checksum", receipt.checksum);
      text("team-memory-content", receipt.content);
    }
  }

  async function run(action, fields = {}) {
    if (busy) return;
    busy = true;
    status = action === "start" ? "teamMemoryStarting" : "teamMemoryChecking";
    let showReceipt = false;
    render();
    try {
      const result = await api("/api/service-node/team-memory", { action, ...fields });
      if (action === "publish" || action === "read") {
        receipt = result;
        showReceipt = true;
        read.elements.reference.value = result.reference;
        status = action === "publish" ? "teamMemoryPublished" : "teamMemoryVerified";
      } else {
        state = result;
        status = result.running ? "teamMemoryReady" : "teamMemoryStopped";
        if (!result.running) receipt = null;
      }
    } catch (error) {
      status = inputErrors.has(error.message) ? error.message : "teamMemoryUnavailable";
      if (action === "status") state = null;
    } finally {
      busy = false;
      render();
      if (showReceipt) resultPanel.focus();
    }
  }

  panel.addEventListener("toggle", () => { if (panel.open) run("status"); });
  document.addEventListener("studio-service-node-updated", () => { if (panel.open) run("status"); });
  document.addEventListener("studio-language", render);
  start.addEventListener("click", () => run("start"));
  stop.addEventListener("click", () => run("stop"));
  check.addEventListener("click", () => run("status"));
  write.addEventListener("submit", event => {
    event.preventDefault();
    run("publish", { title: write.elements.title.value, body: write.elements.body.value });
  });
  read.addEventListener("submit", event => {
    event.preventDefault();
    run("read", { reference: read.elements.reference.value.trim() });
  });
  render();
})();
