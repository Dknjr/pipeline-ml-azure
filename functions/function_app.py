"""Function App unique (Flex Consumption, Python 3.12, modèle v2) : dispatcher, worker, recent.

- dispatcher (poste C) : déclencheur Event Grid sur BlobCreated dans input/ ; valide le fichier,
  envoie un message dans la file inference-requests, ou copie le fichier dans rejected/ avec le motif.
- worker (poste C)     : déclencheur file d'attente ; appelle l'API /predict, écrit output/ et Cosmos DB,
  de façon idempotente (id = nom du blob + ETag). 5 tentatives puis inference-requests-poison (host.json).
- recent (poste D)     : GET /api/recent, les 20 dernières inférences, CORS limité à l'origine du site.

Réglages (paramètres d'application, jamais dans le code) : AzureWebJobsStorage__accountName,
API_URL, COSMOS_ENDPOINT, COSMOS_DATABASE, COSMOS_CONTAINER, ALLOWED_ORIGIN, MAX_FILE_BYTES,
EXPECTED_COLUMNS (contrat 2), API_TIMEOUT_SECONDS.
Connexions par identité managée (DefaultAzureCredential) : aucune clé ni chaîne de connexion.
"""
import csv
import io
import json
import logging
import os
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, unquote

import azure.functions as func
import httpx

try:                                    # telemetry.py est fourni par le poste D
    from telemetry import record_inference
except ImportError:                     # pas encore fusionné : le worker tourne quand même
    def record_inference(file_name: str, duration_ms: float, success: bool = True) -> None:
        logging.info("télémétrie absente : %s success=%s durée=%.1f ms", file_name, success, duration_ms)

app = func.FunctionApp()

QUEUE_NAME = "inference-requests"
INPUT_CONTAINER, OUTPUT_CONTAINER, REJECTED_CONTAINER = "input", "output", "rejected"
ALLOWED_EXTENSIONS = {".csv"}                                  # contrat 2
MAX_FILE_BYTES = int(os.getenv("MAX_FILE_BYTES", str(1_000_000)))
# Contrat 2 : colonnes attendues, dans l'ordre (ex. « age,revenu,anciennete »). Tant que la liste
# n'est pas figée (variable vide), seul un en-tête non vide et sans doublon est exigé.
EXPECTED_COLUMNS = [c.strip() for c in os.getenv("EXPECTED_COLUMNS", "").split(",") if c.strip()]
HEADER_READ_BYTES = 8192
# 30 s : le démarrage à froid de Container Apps (0 réplica au repos) a déjà pris près de 10 s.
API_TIMEOUT_SECONDS = float(os.getenv("API_TIMEOUT_SECONDS", "30"))

# Clients réutilisés d'une exécution à l'autre (créés une seule fois par instance).
_http = httpx.Client(timeout=httpx.Timeout(API_TIMEOUT_SECONDS))
_clients: dict = {}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")      # format des contrats 4 et 5


def blob_service():
    """Identité managée sur Azure (AzureWebJobsStorage__accountName), Azurite en local."""
    if "blob" not in _clients:
        from azure.storage.blob import BlobServiceClient

        account = os.getenv("AzureWebJobsStorage__accountName")
        if account:
            from azure.identity import DefaultAzureCredential

            _clients["blob"] = BlobServiceClient(f"https://{account}.blob.core.windows.net",
                                                 credential=DefaultAzureCredential())
        else:
            _clients["blob"] = BlobServiceClient.from_connection_string(os.environ["AzureWebJobsStorage"])
    return _clients["blob"]


def cosmos_container():
    if "cosmos" not in _clients:
        from azure.cosmos import CosmosClient

        key = os.getenv("COSMOS_KEY")          # émulateur local uniquement ; jamais défini sur Azure
        if key:
            credential = key
        else:
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential()
        client = CosmosClient(os.environ["COSMOS_ENDPOINT"], credential=credential)
        _clients["cosmos"] = (client.get_database_client(os.getenv("COSMOS_DATABASE", "pipeline"))
                              .get_container_client(os.getenv("COSMOS_CONTAINER", "inferences")))
    return _clients["cosmos"]


# --------------------------------------------------------------------------- dispatcher (poste C)
def check_header(header_line: str) -> str | None:
    """Renvoie le motif de rejet, ou None si l'en-tête respecte le contrat 2."""
    columns = [c.strip() for c in next(csv.reader([header_line]), [])]
    if not any(columns):
        return "en-tête CSV absent"
    if EXPECTED_COLUMNS:
        if columns != EXPECTED_COLUMNS:
            return f"colonnes {columns} différentes du contrat {EXPECTED_COLUMNS}"
    elif not all(columns) or len(set(columns)) != len(columns):
        return f"en-tête invalide {columns} (colonne vide ou en double)"
    return None


def read_header(blob_name: str) -> str:
    head = (blob_service().get_blob_client(INPUT_CONTAINER, blob_name)
            .download_blob(offset=0, length=HEADER_READ_BYTES).readall())
    lines = head.decode("utf-8-sig").splitlines()
    return lines[0] if lines else ""


def reject(blob_name: str, reason: str) -> None:
    """Copie le fichier dans rejected/ (motif en métadonnée) et écrit <nom>.reason.json à côté."""
    service = blob_service()
    source = service.get_blob_client(INPUT_CONTAINER, blob_name)
    rejected = service.get_container_client(REJECTED_CONTAINER)
    # Les métadonnées n'acceptent que l'ASCII : motif encodé (urllib.parse.unquote pour le relire).
    rejected.upload_blob(blob_name, source.download_blob().chunks(), overwrite=True,
                         metadata={"reason": quote(reason)})
    details = {"blobName": blob_name, "reason": reason, "rejectedAt": utc_now()}
    rejected.upload_blob(f"{blob_name}.reason.json",
                         json.dumps(details, ensure_ascii=False).encode("utf-8"), overwrite=True)


@app.function_name("dispatcher")
@app.event_grid_trigger(arg_name="event")
@app.queue_output(arg_name="out", queue_name=QUEUE_NAME, connection="AzureWebJobsStorage")
def dispatcher(event: func.EventGridEvent, out: func.Out[str]) -> None:
    data = event.get_json()
    url = data.get("url", "")
    blob_name = unquote(url.split(f"/{INPUT_CONTAINER}/", 1)[-1])
    size = int(data.get("contentLength", 0))
    ext = os.path.splitext(blob_name)[1].lower()

    reason = None
    if ext not in ALLOWED_EXTENSIONS:
        reason = f"extension {ext or '(aucune)'} refusée"
    elif size == 0 or size > MAX_FILE_BYTES:
        reason = f"taille {size} octets hors limite"
    else:
        try:
            reason = check_header(read_header(blob_name))
        except UnicodeDecodeError:
            reason = "fichier non encodé en UTF-8"

    if reason:
        logging.warning("Fichier rejeté %s : %s", blob_name, reason)
        reject(blob_name, reason)
        return

    message = {"blobName": blob_name, "etag": data.get("eTag"), "size": size,
               "receivedAt": utc_now()}                                       # contrat 4
    out.set(json.dumps(message))
    logging.info("Message envoyé dans %s : %s", QUEUE_NAME, message)


# --------------------------------------------------------------------------- worker (poste C)
def parse_rows(content: bytes) -> list[list[float]]:
    """Lignes du CSV converties en vecteurs de features, dans l'ordre des colonnes du contrat 2."""
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    columns = EXPECTED_COLUMNS or [c.strip() for c in (reader.fieldnames or [])]
    rows = []
    for line in reader:
        line = {(k or "").strip(): v for k, v in line.items()}
        if not any((v or "").strip() for v in line.values()):
            continue                                                            # ligne vide
        rows.append([float(line[c]) for c in columns])
    if not rows:
        raise ValueError("aucune ligne de données")
    return rows


def predict(file_name: str, features: list[float]) -> tuple[dict, float]:
    """Appelle POST /predict ; enregistre la télémétrie, que l'appel réussisse ou non."""
    start = time.perf_counter()
    try:
        response = _http.post(f"{os.environ['API_URL'].rstrip('/')}/predict", json={"features": features})
        response.raise_for_status()
        result = response.json()
    except Exception:
        record_inference(file_name=file_name, duration_ms=(time.perf_counter() - start) * 1000, success=False)
        raise                                       # exception = nouvelle tentative (5 au maximum)
    duration_ms = (time.perf_counter() - start) * 1000
    record_inference(file_name=file_name, duration_ms=duration_ms, success=True)
    return result, duration_ms


def summarize(results: list[dict]) -> tuple[str, float, str]:
    """Une prédiction par fichier (contrat 5) : la classe majoritaire et sa confiance moyenne."""
    prediction = Counter(r["prediction"] for r in results).most_common(1)[0][0]
    confidences = [r["confidence"] for r in results if r["prediction"] == prediction]
    return prediction, round(sum(confidences) / len(confidences), 4), results[0]["model_version"]


def build_document(doc_id: str, blob_name: str, results: list[dict], total_ms: float) -> dict:
    prediction, confidence, model_version = summarize(results)
    return {                                                                   # contrat 5
        "id": doc_id,
        "fileName": blob_name,
        "timestamp": utc_now(),
        "prediction": prediction,
        "confidence": confidence,
        "modelVersion": model_version,
        "durationMs": round(total_ms),
    }


MAX_DEQUEUE_COUNT = 5                   # doit rester égal à extensions.queues.maxDequeueCount (host.json)


@app.function_name("worker")
@app.queue_trigger(arg_name="msg", queue_name=QUEUE_NAME, connection="AzureWebJobsStorage")
def worker(msg: func.QueueMessage) -> None:
    """Toute exception relance le message (30 s plus tard) ; après 5 échecs, le runtime le déplace
    dans inference-requests-poison, où il reste pour diagnostic et rejeu (voir README, C4)."""
    try:
        process(msg)
    except Exception:
        if (msg.dequeue_count or 0) >= MAX_DEQUEUE_COUNT:
            logging.error("Échec définitif après %s tentatives, message déplacé dans %s-poison : %s",
                          msg.dequeue_count, QUEUE_NAME, msg.get_body().decode("utf-8", "replace"))
        else:
            logging.warning("Échec de la tentative %s/%s, nouvel essai dans 30 s",
                            msg.dequeue_count, MAX_DEQUEUE_COUNT)
        raise


def process(msg: func.QueueMessage) -> None:
    request = json.loads(msg.get_body().decode("utf-8"))
    blob_name = request["blobName"]
    doc_id = f"{blob_name}:{request['etag']}"                               # clé d'idempotence
    logging.info("Traitement de %s (tentative %s)", doc_id, msg.dequeue_count)

    # 1. lecture du fichier input/<blobName>
    content = blob_service().get_blob_client(INPUT_CONTAINER, blob_name).download_blob().readall()
    rows = parse_rows(content)

    # 2. un appel à l'API par ligne (client HTTP partagé, délai d'expiration)
    results, total_ms = [], 0.0
    for features in rows:
        result, duration_ms = predict(blob_name, features)
        results.append(result)
        total_ms += duration_ms
    document = build_document(doc_id, blob_name, results, total_ms)

    # 3. JSON complet dans output/<blobName>.json (écrasé si rejoué : idempotent)
    output = {**document, "etag": request["etag"],
              "rows": [{"features": f, **r} for f, r in zip(rows, results)]}
    blob_service().get_container_client(OUTPUT_CONTAINER).upload_blob(
        f"{blob_name}.json", json.dumps(output, ensure_ascii=False).encode("utf-8"), overwrite=True)

    # 4. upsert Cosmos DB (même id = même document, pas de doublon) ; 5. métriques : voir predict()
    cosmos_container().upsert_item(document)
    logging.info("Inférence terminée %s : %s (%.0f ms)", doc_id, document["prediction"], total_ms)


# --------------------------------------------------------------------------- recent (poste D)
RECENT_LIMIT = 20
RECENT_QUERY = (
    f"SELECT TOP {RECENT_LIMIT} c.id, c.fileName, c.timestamp, c.prediction, "
    "c.confidence, c.modelVersion, c.durationMs FROM c ORDER BY c.timestamp DESC"
)


def _fake_items() -> list[dict]:
    """Données factices au format du contrat 5, pour tester en local sans Cosmos DB (FAKE_DATA=1)."""
    import random

    now = datetime.now(timezone.utc)
    items = []
    for i in range(RECENT_LIMIT):
        name = f"exemple-{i:02d}.csv"
        items.append({
            "id": f"{name}:0x8DDFAKE{i:02d}",
            "fileName": name,
            "timestamp": (now - timedelta(minutes=3 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "prediction": random.choice(["maligne", "benigne"]),
            "confidence": round(random.uniform(0.5, 1.0), 2),
            "modelVersion": "1.0.0",
            "durationMs": random.randint(40, 400),
        })
    return items


def _cors_headers() -> dict:
    origin = os.getenv("ALLOWED_ORIGIN", "")
    return {"Access-Control-Allow-Origin": origin} if origin else {}


@app.function_name("recent")
@app.route(route="recent", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def recent(req: func.HttpRequest) -> func.HttpResponse:
    """GET /api/recent : les 20 dernières inférences (contrat 5), les plus récentes en premier."""
    try:
        if os.getenv("FAKE_DATA") == "1":
            items = _fake_items()
        else:
            # client partagé avec le worker ; la clé de partition est /fileName,
            # la requête doit donc parcourir toutes les partitions
            items = list(cosmos_container().query_items(RECENT_QUERY, enable_cross_partition_query=True))
        return func.HttpResponse(json.dumps(items), mimetype="application/json",
                                 headers=_cors_headers())
    except Exception:
        logging.exception("Échec de la lecture des inférences récentes")
        return func.HttpResponse(json.dumps({"error": "lecture des inférences impossible"}),
                                 status_code=500, mimetype="application/json",
                                 headers=_cors_headers())
