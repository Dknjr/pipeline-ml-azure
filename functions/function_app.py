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
from datetime import datetime, timezone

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
@app.function_name("recent")
@app.route(route="recent", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def recent(req: func.HttpRequest) -> func.HttpResponse:
    items: list[dict] = []
    # TODO poste D : requête Cosmos DB « SELECT TOP 20 * FROM c ORDER BY c.timestamp DESC »
    headers = {"Access-Control-Allow-Origin": os.getenv("ALLOWED_ORIGIN", "")}
    return func.HttpResponse(json.dumps(items), mimetype="application/json", headers=headers)
