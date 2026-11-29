"""Télémétrie du pipeline (poste D) : métriques personnalisées envoyées à Application Insights.

Utilisation dans le worker (poste C), une ligne après chaque appel à l'API :

    from telemetry import record_inference
    record_inference(file_name=request["blobName"], duration_ms=120.5, success=True)

Métriques créées (table customMetrics d'Application Insights, requêtes dans docs/kql/) :
  - inferences_total  : compteur, +1 par inférence ; dimensions fileName et success ;
  - model_latency_ms  : histogramme de la durée de l'appel à /predict (inférences réussies) ; dimension fileName.

Sans APPLICATIONINSIGHTS_CONNECTION_STRING (en local), OpenTelemetry ne fait rien :
le code tourne sans erreur et sans rien envoyer. Mettre TELEMETRY_DEBUG=1 pour voir les valeurs
dans les journaux. Sur Azure, la chaîne de connexion est posée par --app-insights (aucun secret dans le dépôt).
"""
import logging
import os

from opentelemetry import metrics

INFERENCES_METRIC = "inferences_total"
LATENCY_METRIC = "model_latency_ms"

logger = logging.getLogger("pipeline.telemetry")

_instruments = None   # (compteur, histogramme), créés une seule fois par instance


def _get_instruments():
    global _instruments
    if _instruments is None:
        if os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
            from azure.monitor.opentelemetry import configure_azure_monitor

            # logger_name : seuls les journaux de « pipeline » partent par ce canal ; ceux de l'hôte
            # Functions y vont déjà par l'intégration Application Insights (pas de doublons).
            configure_azure_monitor(logger_name="pipeline", enable_live_metrics=False)
        meter = metrics.get_meter("pipeline")
        _instruments = (
            meter.create_counter(INFERENCES_METRIC, unit="1", description="Nombre d'inférences"),
            meter.create_histogram(LATENCY_METRIC, unit="ms", description="Durée de l'appel à /predict"),
        )
    return _instruments


def record_inference(file_name: str, duration_ms: float, success: bool = True) -> None:
    """Enregistre une inférence. Ne lève jamais d'exception : la télémétrie ne doit pas casser le worker."""
    try:
        counter, latency = _get_instruments()
        counter.add(1, {"fileName": file_name, "success": str(success).lower()})
        if success:
            latency.record(float(duration_ms), {"fileName": file_name})
        if os.getenv("TELEMETRY_DEBUG") == "1":
            logger.info("métriques : %s success=%s durée=%.1f ms", file_name, success, duration_ms)
    except Exception:
        logger.exception("Télémétrie : échec de l'enregistrement (ignoré)")
