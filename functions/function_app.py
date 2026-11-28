"""Function App unique (Flex Consumption, Python 3.12, modèle v2) : dispatcher, worker, recent.

- dispatcher (poste C) : déclencheur Event Grid sur BlobCreated dans input/ ; valide le fichier,
  envoie un message dans la file inference-requests, ou copie le fichier dans rejected/ avec le motif.
- worker (poste C)     : déclencheur file d'attente ; appelle l'API /predict, écrit output/ et Cosmos DB,
  de façon idempotente (id = nom du blob + ETag). 5 tentatives puis inference-requests-poison (host.json).
- recent (poste D)     : GET /api/recent, les 20 dernières inférences, CORS limité à l'origine du site.

Réglages (paramètres d'application, jamais dans le code) : AzureWebJobsStorage__accountName,
API_URL, COSMOS_ENDPOINT, COSMOS_DATABASE, COSMOS_CONTAINER, ALLOWED_ORIGIN, MAX_FILE_BYTES.
Connexions par identité managée (DefaultAzureCredential) : aucune clé ni chaîne de connexion.
"""
import json
import logging
import os
from datetime import datetime, timedelta, timezone

import azure.functions as func

app = func.FunctionApp()

QUEUE_NAME = "inference-requests"
ALLOWED_EXTENSIONS = {".csv"}                                  # contrat 2 : à adapter
MAX_FILE_BYTES = int(os.getenv("MAX_FILE_BYTES", str(1_000_000)))


# --------------------------------------------------------------------------- dispatcher (poste C)
@app.function_name("dispatcher")
@app.event_grid_trigger(arg_name="event")
@app.queue_output(arg_name="out", queue_name=QUEUE_NAME, connection="AzureWebJobsStorage")
def dispatcher(event: func.EventGridEvent, out: func.Out[str]) -> None:
    data = event.get_json()
    url = data.get("url", "")
    blob_name = url.split("/input/", 1)[-1]
    size = int(data.get("contentLength", 0))
    ext = os.path.splitext(blob_name)[1].lower()

    reason = None
    if ext not in ALLOWED_EXTENSIONS:
        reason = f"extension {ext or '(aucune)'} refusée"
    elif size == 0 or size > MAX_FILE_BYTES:
        reason = f"taille {size} octets hors limite"
    # TODO poste C : valider le schéma (colonnes du contrat 2) en lisant l'en-tête du blob

    if reason:
        logging.warning("Fichier rejeté %s : %s", blob_name, reason)
        # TODO poste C : copier le blob dans rejected/ avec le motif (métadonnée ou fichier .reason.json)
        return

    message = {"blobName": blob_name, "etag": data.get("eTag"), "size": size,
               "receivedAt": datetime.now(timezone.utc).isoformat()}          # contrat 4
    out.set(json.dumps(message))
    logging.info("Message envoyé dans %s : %s", QUEUE_NAME, message)


# --------------------------------------------------------------------------- worker (poste C)
@app.function_name("worker")
@app.queue_trigger(arg_name="msg", queue_name=QUEUE_NAME, connection="AzureWebJobsStorage")
def worker(msg: func.QueueMessage) -> None:
    request = json.loads(msg.get_body().decode("utf-8"))
    doc_id = f"{request['blobName']}:{request['etag']}"                     # clé d'idempotence
    logging.info("Traitement de %s (tentative %s)", doc_id, msg.dequeue_count)
    # TODO poste C :
    #   1. lire le fichier input/<blobName> ;
    #   2. appeler POST {API_URL}/predict avec un client HTTP réutilisé (créé hors de la fonction)
    #      et un délai d'expiration ; une exception = nouvelle tentative, 5 au maximum, puis file poison ;
    #   3. écrire le JSON complet dans output/<blobName>.json ;
    #   4. upsert du document Cosmos DB (contrat 5) avec id = doc_id ;
    #   5. émettre les métriques personnalisées (nombre d'inférences, latence).


# --------------------------------------------------------------------------- recent (poste D)
RECENT_LIMIT = 20
RECENT_QUERY = (
    f"SELECT TOP {RECENT_LIMIT} c.id, c.fileName, c.timestamp, c.prediction, "
    "c.confidence, c.modelVersion, c.durationMs FROM c ORDER BY c.timestamp DESC"
)
_cosmos_container = None          # client Cosmos créé une seule fois, réutilisé entre les appels


def _get_container():
    """Conteneur Cosmos DB, connexion par identité managée (aucune clé)."""
    global _cosmos_container
    if _cosmos_container is None:
        from azure.cosmos import CosmosClient
        from azure.identity import DefaultAzureCredential

        client = CosmosClient(os.environ["COSMOS_ENDPOINT"], credential=DefaultAzureCredential())
        _cosmos_container = (client.get_database_client(os.getenv("COSMOS_DATABASE", "pipeline"))
                             .get_container_client(os.getenv("COSMOS_CONTAINER", "inferences")))
    return _cosmos_container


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
            "timestamp": (now - timedelta(minutes=3 * i)).isoformat(timespec="seconds"),
            "prediction": random.choice(["oui", "non"]),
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
            # la clé de partition est /fileName : la requête doit parcourir toutes les partitions
            items = list(_get_container().query_items(RECENT_QUERY, enable_cross_partition_query=True))
        return func.HttpResponse(json.dumps(items), mimetype="application/json",
                                 headers=_cors_headers())
    except Exception:
        logging.exception("Échec de la lecture des inférences récentes")
        return func.HttpResponse(json.dumps({"error": "lecture des inférences impossible"}),
                                 status_code=500, mimetype="application/json",
                                 headers=_cors_headers())