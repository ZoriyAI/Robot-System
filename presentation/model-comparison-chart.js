import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip } from "chart.js";

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip);

export function mountModelComparison(details) {
  const data = JSON.parse(details.querySelector("[data-comparison-data]").textContent);
  const panel = details.querySelector("[data-comparison-panel]");
  const selector = panel.querySelector("select");
  const canvas = panel.querySelector("canvas");
  const number = new Intl.NumberFormat(document.documentElement.lang, { maximumFractionDigits: 1 });
  const datasets = metric => data.threads.map(thread => ({
    label: thread.label,
    backgroundColor: thread.color,
    borderRadius: 3,
    data: metric.values[thread.count],
  }));
  const chart = new Chart(canvas, {
    type: "bar",
    data: { labels: data.models, datasets: datasets(data.metrics[0]) },
    options: {
      indexAxis: "y",
      animation: false,
      maintainAspectRatio: false,
      interaction: { mode: "nearest", intersect: true },
      scales: {
        x: {
          beginAtZero: true,
          grid: { color: "#35505b" },
          ticks: { color: "#c1d3dc", maxTicksLimit: 5 },
          title: { display: true, text: data.units, color: "#c1d3dc" },
        },
        y: {
          grid: { display: false },
          ticks: {
            color: "#dce9eb",
            callback(value) {
              const label = this.getLabelForValue(value);
              return this.chart.width < 480 && label.length > 19 ? label.slice(0, 18) + "…" : label;
            },
          },
        },
      },
      plugins: {
        tooltip: {
          callbacks: {
            label: context => context.dataset.label + " · " + number.format(context.parsed.x) + " " + data.units,
          },
        },
      },
    },
  });
  panel.hidden = false;
  chart.resize();
  selector.addEventListener("change", () => {
    const metric = data.metrics.find(item => item.id === selector.value);
    chart.data.datasets = datasets(metric);
    canvas.setAttribute("aria-label", metric.label);
    chart.update();
  });
}
