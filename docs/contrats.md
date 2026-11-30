# Contrats d'interface (à figer ensemble dès J1-J2)

Une fois figés, ces formats ne changent plus sans prévenir toute l'équipe : chacun développe en
parallèle en s'appuyant dessus.

## 1. Jeu de données et tâche (toute l'équipe, proposé par B)

- Jeu de données : **Breast Cancer Wisconsin (Diagnostic)**, UCI Machine Learning Repository,
  https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic — licence **CC BY 4.0**
  (569 lignes, 30 colonnes numériques, < 1 Mo ; copie incluse dans scikit-learn, préparée par `model/prepare_data.py`)
- Tâche : **classification binaire** du diagnostic d'une tumeur : `maligne` ou `benigne`
- Métriques (jeu de test, 20 %, graine 42) : F1 macro 0,9615 et AUC 0,9942, contre 0,3871 et 0,5
  pour la référence naïve (classe majoritaire) — voir `model/metrics.json`

## 2. Fichier déposé dans `input/` (B et C)

- Extension acceptée : `.csv`, séparateur virgule, point pour les décimales
- Taille maximale : 1 Mo (`MAX_FILE_BYTES`)
- Contenu : **une ligne d'en-tête + une seule ligne de valeurs** (un fichier = une prédiction)
- Pas de colonne `diagnostic` (c'est ce que l'on prédit)
- Colonnes attendues, **dans cet ordre exact** (30) :

  mean_radius, mean_texture, mean_perimeter, mean_area, mean_smoothness, mean_compactness,
  mean_concavity, mean_concave_points, mean_symmetry, mean_fractal_dimension,
  radius_error, texture_error, perimeter_error, area_error, smoothness_error, compactness_error,
  concavity_error, concave_points_error, symmetry_error, fractal_dimension_error,
  worst_radius, worst_texture, worst_perimeter, worst_area, worst_smoothness, worst_compactness,
  worst_concavity, worst_concave_points, worst_symmetry, worst_fractal_dimension

- Tout autre fichier → copié dans `rejected/` avec le motif

## 3. API `POST /predict` (B et C)

```json
// requête : les 30 valeurs de la ligne, dans l'ordre du contrat 2
{ "features": [17.99, 10.38, 122.8, "... 30 nombres au total ..."] }
// réponse 200
{ "prediction": "maligne", "confidence": 0.96, "model_version": "1.0.0" }
```

Valeurs possibles de `prediction` : `"maligne"` ou `"benigne"` (sans accent). `confidence` : probabilité
de la classe prédite, entre 0 et 1.

Erreurs : 422 (entrée invalide, corps absent ou nombre de valeurs différent de 30), 503 (modèle non chargé).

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
  "prediction": "maligne",
  "confidence": 0.82,
  "modelVersion": "1.0.0",
  "durationMs": 120
}
```

Clé de partition : `/fileName`. Écriture en upsert (idempotente).
