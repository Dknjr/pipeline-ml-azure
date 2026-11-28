// Tableau de bord (poste D) : lit /api/recent toutes les 30 s, met à jour le tableau et le graphique.
// API_BASE : URL de la Function App (ex. https://func-<equipe>.azurewebsites.net). Ce n'est pas un secret.
const API_BASE = "https://func-EQUIPE.azurewebsites.net";
const REFRESH_MS = 30_000;

const chart = new Chart(document.getElementById("chart"), {
  type: "bar",
  data: { labels: [], datasets: [{ label: "Nombre de prédictions par classe", data: [] }] },
  options: { maintainAspectRatio: false, plugins: { legend: { display: false } } },
});

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

async function refresh() {
  try {
    const res = await fetch(`${API_BASE}/api/recent`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const items = await res.json();   // contrat 5 : id, timestamp, fileName, prediction, confidence, modelVersion, durationMs

    document.getElementById("rows").innerHTML = items.length
      ? items.map((it) => `<tr><td>${escapeHtml(it.timestamp)}</td><td>${escapeHtml(it.fileName)}</td>
          <td>${escapeHtml(it.prediction)}</td><td>${escapeHtml(it.confidence)}</td>
          <td>${escapeHtml(it.modelVersion)}</td><td>${escapeHtml(it.durationMs)}</td></tr>`).join("")
      : '<tr><td colspan="6" class="muted">Aucune inférence pour l\'instant.</td></tr>';

    const counts = {};
    items.forEach((it) => { counts[it.prediction] = (counts[it.prediction] || 0) + 1; });
    chart.data.labels = Object.keys(counts);
    chart.data.datasets[0].data = Object.values(counts);
    chart.update();
    document.getElementById("updated").textContent = new Date().toLocaleTimeString("fr-FR");
  } catch (err) {
    document.getElementById("updated").textContent = `erreur (${err.message})`;
  }
}

refresh();
setInterval(refresh, REFRESH_MS);
