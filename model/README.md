# Modèle (poste B)

1. `pip install -r model/requirements.txt`
2. `python model/prepare_data.py` : crée `model/data/breast_cancer.csv` (dossier ignoré par Git)
3. `python model/train.py --data model/data/breast_cancer.csv --target diagnostic`
4. Commiter `model-<version>.joblib` (< 100 Mo) et `metrics.json`, puis copier le modèle dans `api/model/`.

| Élément | Valeur |
|---|---|
| Jeu de données | Breast Cancer Wisconsin (Diagnostic), UCI — https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic — licence CC BY 4.0 (copie incluse dans scikit-learn) |
| Tâche | Classification binaire du diagnostic : `maligne` / `benigne` (30 mesures numériques en entrée) |
| Métriques (test 20 %, graine 42) | F1 macro **0,9615** et AUC **0,9942**, contre 0,3871 et 0,5 pour la référence naïve (classe majoritaire) |
| Version | 1.0.0 |
