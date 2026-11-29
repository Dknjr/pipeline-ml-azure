"""API d'inférence (poste B) : GET /health, GET /version, POST /predict, GET /metrics.

Toute la configuration passe par des variables d'environnement (aucun secret dans le code) :
  MODEL_PATH                              chemin du modèle joblib (défaut : model/model-1.0.0.joblib)
  API_VERSION                             version de l'API (injectée par la CI)
  APPLICATIONINSIGHTS_CONNECTION_STRING   active la télémétrie OpenTelemetry si présente
Le corps de /predict suit le contrat 3 de docs/contrats.md : à adapter au jeu de données.
"""
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

import joblib
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

if os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor()

API_VERSION = os.getenv("API_VERSION", "0.1.0")
MODEL_PATH = Path(os.getenv("MODEL_PATH", "model/model-1.0.0.joblib"))

state = {"model": None, "model_version": None, "load_seconds": None}
stats = {"calls": 0, "total_ms": 0.0}
lock = Lock()


def load_model() -> None:
    start = time.perf_counter()
    if MODEL_PATH.exists():
        bundle = joblib.load(MODEL_PATH)
        state["model"] = bundle["model"]
        state["model_version"] = bundle.get("version", "inconnue")
    state["load_seconds"] = round(time.perf_counter() - start, 3)


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_model()          # chargé une fois au démarrage du conteneur
    yield


app = FastAPI(title="API d'inférence", version=API_VERSION, lifespan=lifespan)

if os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    # FastAPI est importé avant configure_azure_monitor() : la classe n'est donc pas instrumentée
    # automatiquement. On instrumente l'application explicitement, sinon aucune requête HTTP
    # (/predict, /health…) n'apparaît dans la table « requests » d'Application Insights.
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)


class PredictRequest(BaseModel):
    features: list[float] = Field(..., min_length=1, description="valeurs dans l'ordre du contrat 3")


class PredictResponse(BaseModel):
    prediction: str
    confidence: float
    model_version: str


@app.get("/health")
def health():
    ok = state["model"] is not None
    if not ok:
        raise HTTPException(status_code=503, detail="modèle non chargé")
    return {"status": "ok", "model_loaded": ok, "load_seconds": state["load_seconds"]}


@app.get("/version")
def version():
    return {"api_version": API_VERSION, "model_version": state["model_version"]}


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    model = state["model"]
    if model is None:
        raise HTTPException(status_code=503, detail="modèle non chargé")
    expected = getattr(model, "n_features_in_", None)
    if expected is not None and len(req.features) != expected:
        raise HTTPException(status_code=422,
                            detail=f"{expected} valeurs attendues, {len(req.features)} reçues")
    start = time.perf_counter()
    proba = model.predict_proba([req.features])[0]
    best = int(proba.argmax())
    elapsed_ms = (time.perf_counter() - start) * 1000
    with lock:
        stats["calls"] += 1
        stats["total_ms"] += elapsed_ms
    return PredictResponse(prediction=str(model.classes_[best]), confidence=round(float(proba[best]), 4),
                           model_version=state["model_version"])


@app.get("/metrics")
def metrics():
    calls = stats["calls"]
    return {"calls": calls, "avg_latency_ms": round(stats["total_ms"] / calls, 2) if calls else 0.0}
