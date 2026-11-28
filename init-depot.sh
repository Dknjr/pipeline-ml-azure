#!/usr/bin/env bash
# Crée le dépôt GitHub du projet à partir de ce dossier, une branche par poste, protège main
# et ajoute les coéquipiers. À lancer UNE fois par Hervé, dans Git Bash, depuis ce dossier :
#   bash init-depot.sh pseudo-github-B pseudo-github-C pseudo-github-D
# Variables facultatives : REPO_NAME (défaut pipeline-ml-azure), PRIVATE=1 pour un dépôt privé.
set -euo pipefail
cd "$(dirname "$0")"
REPO_NAME=${REPO_NAME:-pipeline-ml-azure}
BRANCHES="poste-a-plateforme poste-b-modele-api poste-c-pipeline poste-d-donnees-web"

command -v gh >/dev/null || { echo "GitHub CLI absente : winget.exe install -e --id GitHub.cli"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "Lancez d'abord : gh auth login"; exit 1; }
git config user.name >/dev/null || { echo "Lancez d'abord : git config --global user.name \"Prenom Nom\""; exit 1; }
OWNER=$(gh api user --jq .login)
REPO="$OWNER/$REPO_NAME"

echo "== 0. Workflows GitHub : _github/ -> .github/ (dossier déposé à part, .github étant protégé à l'écriture distante)"
if [ -d _github ]; then mkdir -p .github && cp -r _github/. .github/ && rm -rf _github; fi
ls .github/workflows

echo "== 1. Premier commit sur main"
[ -d .git ] || git init -b main
git add .
git commit -m "Structure de base du projet (model, api, functions, web, infra, docs, CI/CD)" || echo "(déjà commité)"

echo "== 2. Création du dépôt $REPO"
if git remote get-url origin >/dev/null 2>&1; then
  git push -u origin main
else
  VIS=--public; [ "${PRIVATE:-0}" = "1" ] && VIS=--private
  gh repo create "$REPO_NAME" $VIS --source=. --push \
    --description "Pipeline de ML événementiel sur Azure — projet de synthèse ECE"
fi

echo "== 3. Une branche par poste"
for b in $BRANCHES; do
  git show-ref --verify --quiet "refs/heads/$b" || git branch "$b" main
  git push -u origin "$b"
done
git switch poste-a-plateforme

echo "== 4. Protection de main : pull request relue par un membre + CI verte"
gh api -X PUT "repos/$REPO/branches/main/protection" --input - <<'JSON' >/dev/null && echo "main protégée" || echo "(protection non appliquée : à faire dans Settings > Branches)"
{ "required_status_checks": { "strict": false, "contexts": ["test"] },
  "enforce_admins": false,
  "required_pull_request_reviews": { "required_approving_review_count": 1 },
  "restrictions": null }
JSON

echo "== 5. Environnement « production » avec relecteur obligatoire (approbation du déploiement)"
MY_ID=$(gh api user --jq .id)
gh api -X PUT "repos/$REPO/environments/production" --input - <<JSON >/dev/null && echo "environnement production créé" || echo "(environnement non créé : dépôt privé ? voir section 4.6 de l'énoncé)"
{ "reviewers": [ { "type": "User", "id": $MY_ID } ] }
JSON

echo "== 6. Coéquipiers (droit d'écriture ; ils reçoivent une invitation par e-mail)"
for u in "$@"; do
  gh api -X PUT "repos/$REPO/collaborators/$u" -f permission=push >/dev/null && echo "invité : $u" || echo "échec de l'invitation : $u"
done

cat <<EOF

Dépôt prêt : https://github.com/$REPO
Chaque membre, après avoir accepté l'invitation :
  git clone https://github.com/$REPO.git
  cd $REPO_NAME
  git switch <sa branche>      # $BRANCHES
EOF
