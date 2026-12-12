const toggle = document.getElementById("motion-toggle");
const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
let reduceMotion = false;

function updateMotion() {
  const reduced = motion.matches || reduceMotion;
  document.documentElement.classList.toggle("reduce-motion", reduced);
  toggle.setAttribute("aria-pressed", String(reduced));
  toggle.disabled = motion.matches;
}

toggle.hidden = false;
toggle.addEventListener("click", () => {
  reduceMotion = !reduceMotion;
  updateMotion();
});
motion.addEventListener("change", updateMotion);
updateMotion();

const cluster = document.querySelector("[data-cluster]");
const steps = [...cluster.querySelectorAll("details")];
const nodes = [...cluster.querySelectorAll("[data-node]")];

function updateRoute() {
  const activeNodes = steps.find(step => step.open)?.dataset.nodes.split(" ") || [];
  for (const node of nodes) node.classList.toggle("active", activeNodes.includes(node.dataset.node));
}

for (const step of steps) step.addEventListener("toggle", updateRoute);
updateRoute();

const languageLink = document.querySelector("[data-language-switch]");
const languageURL = new URL(languageLink.href);

function updateLanguageLink() {
  languageURL.hash = location.hash;
  languageLink.href = languageURL.href;
}

window.addEventListener("hashchange", updateLanguageLink);
updateLanguageLink();
