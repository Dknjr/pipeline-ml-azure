# Contrats d'interface (à figer ensemble dès J1-J2)

Une fois figés, ces formats ne changent plus sans prévenir toute l'équipe : chacun développe en
parallèle en s'appuyant dessus.

## 1. Jeu de données et tâche (toute l'équipe, proposé par B)

- Jeu de données : **À COMPLÉTER** (lien, licence, taille < 50 Mo)
- Tâche : **À COMPLÉTER** (classification, régression…)

## 2. Fichier déposé dans `input/` (B et C)

- Extension acceptée : `.csv`
- Taille maximale : 1 Mo (`MAX_FILE_BYTES`)
- Colonnes attendues, dans l'ordre : **À COMPLÉTER**
- Tout autre fichier → copié dans `rejected/` avec le motif

## 3. API `POST /predict` (B et C)

```json
// requête
{ "features": [0.0, 0.0, 0.0] }
// réponse 200
{ "prediction": "oui", "confidence": 0.82, "model_version": "1.0.0" }
```

Erreurs : 422 (entrée invalide ou corps absent), 503 (modèle non chargé).

## 4. Message de la file `inference-requests` (C)

```json
{ "blobName": "clients-2026-12-01.csv", "etag": "0x8DD...", "size": 2048, "receivedAt": "2026-12-01T10:15:00Z" }
```

Clé d'idempotence : `blobName + ":" + etag`. 5 tentatives, puis `inference-requests-poison`.

## 5. Document Cosmos DB `pipeline/inferences` (C écrit, D lit)

```json
{
  "id": "clients-2026-12-01.csv:0x8DD...",
  "fileName": "clients-2026-12-01.csv",
  "timestamp": "2026-12-01T10:15:04Z",
  "prediction": "oui",
  "confidence": 0.82,
  "modelVersion": "1.0.0",
  "durationMs": 120
}
```

Clé de partition : `/fileName`. Écriture en upsert (idempotente).
