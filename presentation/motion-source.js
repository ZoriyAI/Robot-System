import { animate } from "motion/mini";

const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
const toggle = document.querySelector(".motion-toggle");
const steps = Array.from(document.querySelectorAll(".step"));
const scenes = steps.map((step) => document.getElementById(step.getAttribute("aria-controls")));
const sceneNotice = document.querySelector("#scene-announcement");
const ramChoices = Array.from(document.querySelectorAll("[data-ram]"));
const command = document.getElementById("training-command");
const russian = document.documentElement.lang === "ru";
const text = russian
  ? { systemMotion: "Без анимации (система)", enableMotion: "Включить анимацию",
      disableMotion: "Без анимации", copied: "Команда скопирована.",
      copyFallback: "Команда выделена. Нажмите Ctrl+C или ⌘C.",
      scene: (index, count) => `Экран ${index} из ${count}` }
  : { systemMotion: "Motion off (system)", enableMotion: "Enable animation",
      disableMotion: "Disable animation", copied: "Command copied.",
      copyFallback: "Command selected. Press Ctrl+C or ⌘C to copy.",
      scene: (index, count) => `Screen ${index} of ${count}` };

let sceneAnimation;
let optOut = false;
let activeScene = 0;

function applyMotionPreference() {
  const reduced = optOut || motionPreference.matches;
  document.body.classList.toggle("reduce-motion", reduced);
  toggle.setAttribute("aria-pressed", String(reduced));
  toggle.disabled = motionPreference.matches;
  toggle.textContent = motionPreference.matches ? text.systemMotion :
    optOut ? text.enableMotion : text.disableMotion;
  if (reduced) sceneAnimation?.cancel();
}

function showScene(index, userAction) {
  sceneAnimation?.cancel();
  activeScene = index;
  for (const [position, scene] of scenes.entries()) {
    scene.hidden = position !== index;
    steps[position].setAttribute("aria-pressed", String(position === index));
  }
  if (userAction) {
    sceneNotice.textContent = `${text.scene(index + 1, scenes.length)}. ${scenes[index].querySelector("h3").textContent}.`;
  }
  if (userAction && !optOut && !motionPreference.matches) {
    sceneAnimation = animate(scenes[index].firstElementChild, {
      opacity: [0.45, 1],
      transform: ["translateY(10px)", "translateY(0px)"],
    }, { duration: 0.38, ease: [0.17, 0.72, 0.23, 1] });
  }
}

function setRam(gib) {
  for (const item of ramChoices) {
    item.setAttribute("aria-pressed", String(item.dataset.ram === gib));
  }
  command.textContent = `python3 -B install.py training-vm --ram-gib ${gib} --vcpus 4`;
}

toggle.hidden = false;
toggle.addEventListener("click", () => {
  optOut = !optOut;
  applyMotionPreference();
});
motionPreference.addEventListener("change", applyMotionPreference);
applyMotionPreference();

document.querySelector(".boot-nav").hidden = false;
for (const [index, step] of steps.entries()) {
  step.addEventListener("click", () => showScene(index, true));
  step.addEventListener("keydown", (event) => {
    const shifts = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: 1, ArrowUp: -1 };
    const shift = shifts[event.key];
    if (shift === undefined) return;
    event.preventDefault();
    const next = (activeScene + shift + steps.length) % steps.length;
    steps[next].focus();
    showScene(next, true);
  });
}
showScene(0, false);

document.querySelector(".preset").hidden = false;
for (const choice of ramChoices) {
  choice.addEventListener("click", () => setRam(choice.dataset.ram));
}
setRam("30");

const copyFeedback = document.getElementById("copy-feedback");
for (const button of document.querySelectorAll("[data-copy]")) {
  button.hidden = false;
  button.addEventListener("click", async () => {
    const snippet = document.getElementById(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(snippet.textContent);
      copyFeedback.textContent = text.copied;
    } catch {
      const range = document.createRange();
      range.selectNodeContents(snippet);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      snippet.focus();
      copyFeedback.textContent = text.copyFallback;
    }
  });
}

let scheduled = false;
function updateProgress() {
  scheduled = false;
  const available = document.documentElement.scrollHeight - window.innerHeight;
  const ratio = available > 0 ? Math.min(1, Math.max(0, window.scrollY / available)) : 0;
  document.documentElement.style.setProperty("--progress", String(ratio));
}

window.addEventListener("scroll", () => {
  if (!scheduled) {
    window.requestAnimationFrame(updateProgress);
    scheduled = true;
  }
}, { passive: true });
window.addEventListener("resize", updateProgress);
updateProgress();

const languageSwitch = document.querySelector("[data-language-switch]");
const alternatePage = new URL(languageSwitch.href);
function keepLanguageLocation() {
  alternatePage.hash = location.hash;
  languageSwitch.href = alternatePage.href;
}
window.addEventListener("hashchange", keepLanguageLocation);
keepLanguageLocation();

const navigation = Array.from(document.querySelectorAll(".site-header nav a"));
const visibleSections = new Set();
const observer = new IntersectionObserver((changes) => {
  for (const view of changes) {
    if (view.isIntersecting) visibleSections.add(view.target.id);
    else visibleSections.delete(view.target.id);
  }
  for (const link of navigation) {
    if (visibleSections.has(link.hash.slice(1))) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}, { rootMargin: "-20% 0px -65% 0px" });
for (const link of navigation) observer.observe(document.querySelector(link.hash));

const costCard = document.getElementById("cloud-cost");
const currency = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", minimumFractionDigits: 4, maximumFractionDigits: 4,
});
for (const scenario of ["cpu", "gpu"]) {
  const minutes = document.getElementById(scenario + "-minutes");
  const output = document.getElementById(scenario + "-cost");
  const rate = Number(costCard.dataset[scenario + "Rate"]);
  const update = () => {
    if (!Number.isFinite(minutes.valueAsNumber) || minutes.valueAsNumber < 1) {
      output.textContent = "—";
      return;
    }
    output.textContent = currency.format(Math.ceil(minutes.valueAsNumber * 60) * rate / 3600);
  };
  minutes.addEventListener("input", update);
  update();
}
