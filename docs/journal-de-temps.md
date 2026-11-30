# Journal de temps (livrable L4)

Une ligne par séance de travail. Chacun ajoute ses lignes ; le poste D fait les totaux en fin de projet.

| Date | Membre | Tâche (code du plan) | Durée (h) | Blocage éventuel |
|---|---|---|---|---|
| 2026-11-28 | Joseph | D1 — installation de l'environnement local | 0,5 | func start lancé hors de functions/ (runtime introuvable) ; identité Git non configurée au premier commit |
| 2026-11-28 | Joseph | D2 — fonction /api/recent | 0,5 | Azurite non démarré : port 10000 refusé au lancement de func start |
| 2026-11-29 | Arthur | B1 — jeu de données, entraînement et métriques | 1,5 | PC lent (4 Go de RAM) |
| 2026-11-29 | Arthur | B2 — API : modèle chargé, 422 si mauvais nombre de valeurs, test | 1 | |
| 2026-11-29 | Joseph | D3 — Création du tableau de bord | 0,5 | Serveur web lancé depuis la racine du dépôt (liste des dossiers au lieu du tableau de bord) |
| 2026-11-29 | Joseph | D4 — telemetry.py + requêtes KQL | 0,6 | Avertissements LF/CRLF de Git sous Windows (sans conséquence grâce à .gitattributes) |
| 2026-11-29 | Joseph | D5 — tableau de bord branché sur func-maje | 0,5 | Site \$web en 404 : aucune étape de publication dans deploy.yml |
| 2026-11-29 | Joseph | D6 — publication du tableau de bord dans \$web par deploy.yml | 0,5 |  |
| 2026-11-29 | Joseph | D6 — rétablit /api/recent (écrasé par la fusion #9), client Cosmos partagé | 0,5 | Fusion #9 : /api/recent remplacé par l'ancien squelette, tableau de bord vide |
| 2026-11-24 | Hervé | Organisation — répartition des tâches de l'équipe | 0,5 | |
| 2026-11-28 | Hervé | Organisation — squelette du dépôt, protection de main, invitations | 1 | |
| 2026-11-28 | Hervé | A1 — régions autorisées, choix de francecentral | 0,5 | Régions restreintes par Azure for Students |
| 2026-11-28 | Hervé | A2, A4, A5 — socle Azure (infra/deploy.sh), identités et rôles, connexion OIDC | 2 | Git Bash : fins de ligne \r dans les sorties az |
| 2026-11-29 | Hervé | A6, A7 — CI/CD, environnement production, premier déploiement vérifié par /version | 1 | Avertissement Node 20 : actions mises à jour |
| 2026-11-29 | Hervé | A3 — budget de 25 $ avec alertes | 0,5 | |
| 2026-11-29 | Hervé | A2 — configure-apps.sh (paramètres, CORS, télémétrie), accès Azure de Joseph | 0,5 | Paramètres manquants signalés par D ; collage multi-lignes refusé par Git Bash |
| 2026-11-29 | Hervé | A8 — abonnement Event Grid vers le dispatcher | 0,5 | |
| 2026-11-29 | Hervé | A11 — relecture et fusion des PR #1 à #11, approbation des déploiements | 0,5 | |
| 2026-11-29 | Joseph | D7 — ajout de captures d'écrans | 0,7 | Git Bash convertit les identifiants /subscriptions/… (MSYS_NO_PATHCONV=1) ; premier test de bout en bout en échec (API sans modèle, 503), diagnostiqué en KQL |
| 2026-11-29 | Joseph | D8 — section Observabilité du README, exemples dans docs/exemples/, retrait de test-d6-001.csv | 0,7 | Fichier de test commité par erreur à la racine du dépôt |
| 2026-11-29 | Arthur | B3 — déploiement vérifié sur Azure, exemple curl et capture dans le README | 1 | az CLI absent : URL lue dans le journal GitHub Actions |
| 2026-11-29 | Joseph | D9 — liens des captures corrigés, variante KQL 2, nouvelles captures | 0,7 | Métriques perdues à l'arrêt des instances Flex (OTEL_METRIC_EXPORT_INTERVAL=10000) ; push refusé après une PR ouverte dans le mauvais sens (#21) |
| 2026-11-29 | Mike-Brady | C2 — dispatcher : validation (extension, taille, en-tête CSV du contrat 2), copie dans rejected/ avec motif | 1 | |
| 2026-11-29 | Mike-Brady | C3 — worker : client HTTP partagé, délai d'expiration, /predict, output/, upsert Cosmos idempotent (contrat 5) ; PR #9 | 1,5 | Connexion GitHub impossible depuis Claude : PR ouverte depuis le navigateur |
| 2026-11-29 | Mike-Brady | C5 — appel de record_inference après chaque appel à l'API (succès et échec) | 0,5 | telemetry.py pas encore fusionné : import protégé |
| 2026-11-29 | Mike-Brady | C3 — délai d'expiration de l'API porté à 30 s, EXPECTED_COLUMNS dans configure-apps.sh | 0,5 | Démarrage à froid de l'API proche de 10 s |
| 2026-11-30 | Joseph | D10 — captures de l'alerte déclenchée, e-mail et codes HTTP par service | 0,7 | Règle d'alerte non créée au premier essai (extension scheduled-query) ; requêtes de l'API absentes d'App Insights (FastAPI non instrumenté), corrigé |
| 2026-11-30 | Mike-Brady | C4 — retries et file poison : journal par tentative, scénario d'échec prouvé en local (5 essais puis inference-requests-poison), rejeu documenté | 1 | Python 3.14 non pris en charge par func : venv 3.12 ; az storage message renvoie une colonne par ligne en tsv (rejeu corrigé) |
| 2026-11-30 | Mike-Brady | C7 — README : correspondance événement Event Grid / message du contrat 4 | 0,25 | |
| 2026-11-29 | Hervé | A9 — README (architecture, déploiement, exemples, restrictions Azure for Students), capture du rejet | 1 | Capture poussée après la fusion de sa PR : récupérée sur une nouvelle branche (cherry-pick) |
| 2026-11-29 | Hervé | A7 — un seul déploiement à la fois (concurrency dans deploy.yml) | 0,5 | ContainerAppOperationInProgress : deux déploiements simultanés après deux fusions rapprochées |
| 2026-11-29 | Hervé | A11 — conflits du journal entre branches B et D résolus, relecture et fusion des PR #12 à #23 | 0,5 | Lignes ajoutées au même endroit du journal par deux branches |
| 2026-11-30 | Hervé | A2 — relance de configure-apps.sh (EXPECTED_COLUMNS ajouté par C) | 0,25 | |
| 2026-11-30 | Hervé | A — sondes liveness et readiness sur /health (infra/probes.sh), captures sondes et 0 réplica | 1 | Premier lancement arrêté : curl en échec pendant le démarrage à froid sous set -e ; nouvelles tentatives ajoutées |
| 2026-11-30 | Hervé | C4 (appui) — file poison prouvée dans Azure : fichier de test, capture, README | 0,5 | Contenu des messages en base64 : décodé pour la capture |
| 2026-11-30 | Hervé | A11 — relecture et fusion des PR #24 à #32, approbation des déploiements | 0,25 | |


## Total par membre

| Membre | Poste | Séances | Total (h) |
|---|---|---|---|
| Hervé | A — plateforme, CI/CD | 16 | 11 |
| Arthur | B — modèle et API | 3 | 3,5 |
| Mike-Brady | C — pipeline événementiel | 6 | 4,75 |
| Joseph | D — données, tableau de bord, observabilité | 11 | 6,4 |
| **Équipe** | | **36** | **25,65** |
