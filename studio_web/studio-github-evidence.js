"use strict";

(() => {
  const panel = byId("github-evidence-panel");
  const settings = byId("github-evidence-settings");
  const settingsFields = byId("github-evidence-settings-fields");
  const read = byId("github-evidence-read");
  const message = byId("github-evidence-message");
  const result = byId("github-evidence-result");
  const path = "/api/service-node/github-evidence";
  let busy = false;
  let loaded = false;
  let enabled = false;
  let snapshot = null;

  function element(name, content = "") {
    const value = document.createElement(name);
    value.textContent = content;
    return value;
  }

  function link(label, href) {
    const target = element("a", label);
    const url = new URL(href);
    if (url.protocol === "https:" && url.hostname === "github.com") {
      target.href = url.href;
      target.target = "_blank";
      target.rel = "noopener";
    }
    return target;
  }

  function phase(item) {
    if (item.conclusion === "success") return t("githubEvidenceStatusPassed");
    if (item.conclusion === "failure") return t("githubEvidenceStatusFailed");
    if (item.status === "in_progress") return t("githubEvidenceStatusRunning");
    if (["queued", "requested", "waiting", "pending"].includes(item.status)) return t("githubEvidenceStatusWaiting");
    const outcomes = { neutral: "Neutral", skipped: "Skipped", cancelled: "Cancelled", timed_out: "TimedOut",
      action_required: "ActionRequired", stale: "Stale", startup_failure: "StartupFailure" };
    if (outcomes[item.conclusion]) return t("githubEvidenceStatus" + outcomes[item.conclusion]);
    return t("githubEvidenceStatusUnknown");
  }

  function showSummary() {
    result.replaceChildren();
    result.hidden = !snapshot;
    if (!snapshot) return;
    const row = (key, value) => {
      const line = element("p", t(key) + " ");
      line.append(element("code", value));
      result.append(line);
    };
    result.append(element("h4", snapshot.repository + " #" + snapshot.pull_request));
    row("githubEvidenceHead", snapshot.head_sha);
    if (snapshot.expected_head && snapshot.expected_head !== snapshot.head_sha) row("githubEvidenceExpected", snapshot.expected_head);
    if (snapshot.state === "head_changed") {
      result.append(element("p", t("githubEvidenceChanged")));
    } else if (snapshot.state === "no_run") {
      result.append(element("p", t("githubEvidenceNoRun")));
    } else if (snapshot.run) {
      const run = snapshot.run;
      result.append(element("p", phase(run)), link(t("githubEvidenceRun", run), run.url));
      if (run.scope === "commit") result.append(element("p", t("githubEvidenceCommitScope")));
      const jobs = element("ul");
      for (const job of run.jobs) jobs.append(element("li", job.name + " · " + phase(job)));
      result.append(jobs);
      if (run.jobs_truncated) result.append(element("small", t("githubEvidenceJobCount", { visible: run.jobs.length, total: run.job_total })));
    }
    const time = element("time", t("teamStatusObserved", {
      time: new Intl.DateTimeFormat(studioLanguage, { dateStyle: "short", timeStyle: "medium" }).format(new Date(snapshot.observed_at)),
    }));
    time.dateTime = snapshot.observed_at;
    const source = element("p");
    source.append(link(t("githubEvidenceOpenPull"), snapshot.pull_url));
    result.append(source, time);
  }

  async function update(action, data = {}) {
    if (busy) return;
    busy = true;
    message.textContent = t("scheduleBusy");
    message.classList.remove("error");
    if (action === "read") {
      snapshot = null;
      showSummary();
    }
    settingsFields.disabled = true;
    for (const field of read.elements) field.disabled = true;
    try {
      const response = await api(path, { action, ...data });
      if (action === "read") {
        snapshot = response;
      } else {
        loaded = true;
        enabled = response.settings?.enabled === true;
        settings.elements.repository.value = response.settings?.repository || "";
        settings.elements.workflow.value = response.settings?.workflow || "ci.yml";
        settings.elements.enabled.checked = response.settings?.enabled ?? true;
        if (action === "save") snapshot = null;
      }
      showSummary();
      message.textContent = action === "save" ? t("githubEvidenceSaved") : "";
      if (action === "read") result.focus();
    } catch (error) {
      message.textContent = error.message;
      message.classList.add("error");
      message.focus();
    } finally {
      busy = false;
      read.hidden = !enabled;
      settingsFields.disabled = false;
      for (const field of read.elements) field.disabled = false;
    }
  }

  panel.addEventListener("toggle", () => { if (panel.open && !loaded) update("settings"); });
  settings.addEventListener("submit", event => {
    event.preventDefault();
    update("save", { repository: settings.elements.repository.value.trim(),
      workflow: settings.elements.workflow.value.trim(), enabled: settings.elements.enabled.checked });
  });
  read.addEventListener("submit", event => {
    event.preventDefault();
    update("read", { pull_request: read.elements.pull_request.valueAsNumber,
      expected_head: read.elements.expected_head.value.trim().toLowerCase() || null });
  });
  document.addEventListener("studio-language", showSummary);
})();
