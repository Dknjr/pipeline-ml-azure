// Tableau de bord (poste D) : lit /api/recent toutes les 30 s, met à jour le tableau et les graphiques.
// Les URL ne sont pas des secrets. En local (page servie sur localhost), on appelle `func start` ;
// sinon la Function App Azure (nom d'hôte : az functionapp show -n <func> -g <rg> --query defaultHostName).
const PROD_API_BASE = "https://func-EQUIPE.azurewebsites.net";   // À REMPLACER à l'étape 5
const LOCAL_API_BASE = "http://localhost:7071";
const IS_LOCAL = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API_BASE = IS_LOCAL ? LOCAL_API_BASE : PROD_API_BASE;
const REFRESH_MS = 30_000;

const $ = (id) => document.getElementById(id);

// Graphique 1 : nombre de prédictions par classe
const classChart = new Chart($("chart-classes"), {
  type: "bar",
  data: { labels: [], datasets: [{ label: "Prédictions", data: [] }] },
  options: {
    maintainAspectRatio: false,
    plugins: { legend: { display: false }, title: { display: true, text: "Prédictions par classe" } },
    scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
  },
});

// Graphique 2 : durée de traitement de chaque inférence, dans l'ordre chronologique
const latencyChart = new Chart($("chart-latency"), {
  type: "line",
  data: { labels: [], datasets: [{ label: "Durée (ms)", data: [], tension: 0.2 }] },
  options: {
    maintainAspectRatio: false,
    plugins: { legend: { display: false }, title: { display: true, text: "Durée de traitement (ms)" } },
    scales: { y: { beginAtZero: true } },
  },
});

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function formatTime(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? (iso ?? "") : d.toLocaleString("fr-FR");
}

function formatConfidence(value) {
  return typeof value === "number" ? `${(value * 100).toFixed(0)} %` : (value ?? "");
}

function renderTable(items) {
  $("rows").innerHTML = items.length
    ? items.map((it) => `<tr>
        <td>${escapeHtml(formatTime(it.timestamp))}</td>
        <td>${escapeHtml(it.fileName)}</td>
        <td>${escapeHtml(it.prediction)}</td>
        <td>${escapeHtml(formatConfidence(it.confidence))}</td>
        <td>${escapeHtml(it.modelVersion)}</td>
        <td>${escapeHtml(it.durationMs)}</td>
      </tr>`).join("")
    : '<tr><td colspan="6" class="muted">Aucune inférence pour l\'instant.</td></tr>';
}

function renderCharts(items) {
  const counts = {};
  items.forEach((it) => { counts[it.prediction] = (counts[it.prediction] || 0) + 1; });
  classChart.data.labels = Object.keys(counts);
  classChart.data.datasets[0].data = Object.values(counts);
  classChart.update();

  const chronological = [...items].reverse();          // l'API renvoie les plus récentes en premier
  latencyChart.data.labels = chronological.map((it) => new Date(it.timestamp).toLocaleTimeString("fr-FR"));
  latencyChart.data.datasets[0].data = chronological.map((it) => it.durationMs);
  latencyChart.update();
}

let loading = false;
async function refresh() {
  if (loading) return;                                  // pas deux appels en même temps
  loading = true;
  try {
    const res = await fetch(`${API_BASE}/api/recent`, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const items = await res.json();   // contrat 5 : id, timestamp, fileName, prediction, confidence, modelVersion, durationMs
    renderTable(items);
    renderCharts(items);
    $("count").textContent = items.length;
    $("updated").textContent = new Date().toLocaleTimeString("fr-FR");
    $("status").textContent = "";
  } catch (err) {
    $("status").textContent = `Erreur de lecture de ${API_BASE}/api/recent (${err.message})`;
  } finally {
    loading = false;
  }
}

$("api").textContent = API_BASE;
refresh();
setInterval(refresh, REFRESH_MS);