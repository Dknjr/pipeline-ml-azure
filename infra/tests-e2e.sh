#!/usr/bin/env bash
# C6 (poste C) : tests de bout en bout sur Azure, avec trois fichiers.
#   1. valide   : exemple-benigne.csv  -> document dans Cosmos DB (vu par /api/recent) + output/<nom>.json
#   2. invalide : exemple-invalide.txt -> copie dans rejected/ + <nom>.reason.json, rien en file ni en sortie
#   3. poison   : 5 échecs du worker   -> message dans inference-requests-poison, rien en sortie
#
# Prérequis : relancer d'abord  EQ=maje bash infra/configure-apps.sh  (API_URL, EXPECTED_COLUMNS, Cosmos),
# puis être connecté avec un compte qui peut lire les clés du compte de stockage (az login).
#
# Utilisation (Git Bash ou Cloud Shell, à la racine du dépôt) :
#   EQ=maje bash infra/tests-e2e.sh                     # les trois tests
#   EQ=maje bash infra/tests-e2e.sh valide invalide     # une partie seulement
#   EQ=maje POISON_MODE=api bash infra/tests-e2e.sh poison
#
# Deux façons de provoquer le cas poison (POISON_MODE) :
#   fichier (défaut) : CSV au bon en-tête mais aux valeurs non numériques. Le dispatcher l'accepte
#                      (seul l'en-tête est contrôlé), le worker échoue à chaque lecture (ValueError).
#                      Aucun réglage Azure n'est modifié.
#   api              : fichier valide, mais API_URL de la Function App pointée vers une adresse
#                      injoignable le temps du test, puis remise à sa valeur d'origine (même en cas
#                      d'arrêt par Ctrl+C ou d'erreur, grâce au trap EXIT). Pendant ce temps, tout autre
#                      fichier déposé par l'équipe échouera aussi : prévenir avant de lancer.
# Les fichiers de test portent un suffixe horaire (e2e-*-HHMMSS) : chaque lancement est indépendant.
set -euo pipefail
export MSYS_NO_PATHCONV=1                       # Git Bash : chemins /subscriptions/... non convertis
az() { command az "$@" | tr -d '\r'; }          # Git Bash : az renvoie des fins de ligne \r\n en -o tsv

: "${EQ:?définir EQ (nom d equipe), ex. EQ=maje bash infra/tests-e2e.sh}"
RG=rg-projet-$EQ; ST=st${EQ}pipe; FUNC=func-$EQ
POISON_MODE=${POISON_MODE:-fichier}
TIMEOUT_OK=${TIMEOUT_OK:-300}                   # valide : démarrage à froid de l'API et des fonctions compris
TIMEOUT_REJET=${TIMEOUT_REJET:-180}
TIMEOUT_POISON=${TIMEOUT_POISON:-480}           # 5 tentatives espacées de 30 s ≈ 2 min 30, plus la marge
SA=(--account-name "$ST" --auth-mode key)
TESTS=("$@"); [ ${#TESTS[@]} -eq 0 ] && TESTS=(valide invalide poison)

DIR=$(cd "$(dirname "$0")/.." && pwd); EX=$DIR/docs/exemples
TMP=$(mktemp -d); SUFFIX=$(date +%H%M%S)
declare -a RESULTS=()
API_URL_ORIG=""

pass() { echo "  PASS  $1"; RESULTS+=("PASS  $1"); }
fail() { echo "  FAIL  $1"; RESULTS+=("FAIL  $1"); }

# attendre CONDITION (une commande) jusqu'à TIMEOUT secondes ; affiche un point toutes les 10 s
wait_for() {
  local timeout=$1; shift; local start=$SECONDS
  until "$@"; do
    (( SECONDS - start >= timeout )) && { echo; return 1; }
    printf '.'; sleep 10
  done
  echo " ok en $(( SECONDS - start )) s"
}

blob_exists() { [ "$(az storage blob exists "${SA[@]}" -c "$1" -n "$2" --query exists -o tsv)" = true ]; }
upload()      { az storage blob upload "${SA[@]}" -c input -f "$1" -n "$2" --overwrite -o none; }
recent()      { curl -s --max-time 60 "https://$FUNC_HOST/api/recent"; }
# sortie lue en entier avant grep : avec pipefail, un grep -q qui ferme le tube ferait échouer curl
in_recent()   { local r; r=$(recent || true); grep -Eq "\"fileName\": *\"$1\"" <<< "$r"; }

# contenu décodé des messages d'une file (le runtime les encode en base64)
queue_has() {
  local c d
  while IFS= read -r c; do
    [ -z "$c" ] && continue
    d=$(printf '%s' "$c" | base64 -d 2>/dev/null || printf '%s' "$c")
    grep -q "\"$2\"" <<< "$d" && return 0
  done < <(az storage message peek "${SA[@]}" -q "$1" --num-messages 32 --query "[].content" -o tsv)
  return 1
}

restore_api_url() {
  if [ -n "$API_URL_ORIG" ]; then
    echo "== Remise d'API_URL à sa valeur d'origine : $API_URL_ORIG"
    az functionapp config appsettings set -n "$FUNC" -g "$RG" -o none --settings "API_URL=$API_URL_ORIG"
    API_URL_ORIG=""
  fi
}
cleanup() { restore_api_url; rm -rf "$TMP"; }
trap cleanup EXIT

echo "== 0. Vérifications préalables"
FUNC_HOST=$(az functionapp show -n "$FUNC" -g "$RG" --query properties.defaultHostName -o tsv)
setting() { az functionapp config appsettings list -n "$FUNC" -g "$RG" --query "[?name=='$1'].value | [0]" -o tsv; }
for s in API_URL EXPECTED_COLUMNS COSMOS_ENDPOINT; do
  [ -n "$(setting $s)" ] || { echo "Paramètre $s absent : relancer d'abord EQ=$EQ bash infra/configure-apps.sh"; exit 1; }
done
API_URL=$(setting API_URL)
echo "Function App : https://$FUNC_HOST   API : $API_URL"
CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 90 "$API_URL/health" || true)   # réveille l'API (0 réplica)
echo "GET /health -> $CODE"
[ "$CODE" = 200 ] || echo "  attention : l'API ne répond pas 200, le test valide risque d'échouer"
echo "Fichiers de test : suffixe $SUFFIX ; mode poison : $POISON_MODE"

# ------------------------------------------------------------------------------------------ valide
test_valide() {
  local name="e2e-valide-$SUFFIX.csv"
  echo; echo "== 1. Fichier valide : $name (exemple-benigne.csv)"
  upload "$EX/exemple-benigne.csv" "$name"
  printf '  attente du document dans /api/recent '
  if wait_for "$TIMEOUT_OK" in_recent "$name"; then
    local all doc; all=$(recent || true)
    doc=$(tr '{' '\n' <<< "$all" | grep -E "\"fileName\": *\"$name\"" || true); doc=${doc%%$'\n'*}
    echo "  document : {${doc%\}*}}"
    pass "valide : document Cosmos DB visible dans /api/recent"
    grep -q '"prediction": *"benigne"' <<< "$doc" && pass "valide : prédiction benigne (diagnostic réel)" \
      || fail "valide : prédiction différente de benigne"
  else
    fail "valide : aucun document dans /api/recent après $TIMEOUT_OK s"
  fi
  blob_exists output "$name.json" && pass "valide : output/$name.json écrit" || fail "valide : output/$name.json absent"
  blob_exists rejected "$name" && fail "valide : fichier copié à tort dans rejected/" || pass "valide : rien dans rejected/"
}

# ---------------------------------------------------------------------------------------- invalide
test_invalide() {
  local name="e2e-invalide-$SUFFIX.txt"
  echo; echo "== 2. Fichier invalide : $name (exemple-invalide.txt)"
  upload "$EX/exemple-invalide.txt" "$name"
  printf '  attente de rejected/%s ' "$name.reason.json"
  if wait_for "$TIMEOUT_REJET" blob_exists rejected "$name.reason.json"; then
    pass "invalide : fichier copié dans rejected/ avec son motif"
    az storage blob download "${SA[@]}" -c rejected -n "$name.reason.json" -f "$TMP/reason.json" -o none
    echo "  motif : $(cat "$TMP/reason.json")"
    grep -q "extension .txt refus" "$TMP/reason.json" && pass "invalide : motif « extension .txt refusée »" \
      || fail "invalide : motif inattendu"
  else
    fail "invalide : rien dans rejected/ après $TIMEOUT_REJET s"
  fi
  sleep 20      # laisse au worker le temps de traiter un éventuel message envoyé à tort
  queue_has inference-requests "$name" && fail "invalide : message présent dans inference-requests" \
    || pass "invalide : aucun message dans inference-requests"
  queue_has inference-requests-poison "$name" && fail "invalide : message présent dans la file poison" \
    || pass "invalide : aucun message dans la file poison"
  blob_exists output "$name.json" && fail "invalide : output/$name.json écrit à tort" || pass "invalide : rien dans output/"
  in_recent "$name" && fail "invalide : document présent dans Cosmos DB" || pass "invalide : aucun document Cosmos DB"
}

# ------------------------------------------------------------------------------------------ poison
test_poison() {
  local name="e2e-poison-$SUFFIX.csv" file
  echo; echo "== 3. Fichier poison : $name (mode $POISON_MODE)"
  if [ "$POISON_MODE" = api ]; then
    file="$EX/exemple-benigne.csv"
    API_URL_ORIG=$API_URL                                   # remis par restore_api_url (aussi via le trap)
    echo "  API_URL -> https://api-injoignable.invalid (temporaire)"
    az functionapp config appsettings set -n "$FUNC" -g "$RG" -o none --settings "API_URL=https://api-injoignable.invalid"
    echo "  attente de 60 s : redémarrage de la Function App avec le nouveau réglage"; sleep 60
  else
    file="$TMP/$name"
    head -1 "$EX/exemple-benigne.csv" | tr -d '\r' > "$file"                          # en-tête du contrat 2
    printf 'abc%.0s,' $(seq 29) >> "$file"; echo "abc" >> "$file"               # 30 valeurs non numériques
  fi
  local start=$SECONDS
  upload "$file" "$name"
  printf '  attente du message dans inference-requests-poison (5 tentatives, ~2 min 30) '
  if wait_for "$TIMEOUT_POISON" queue_has inference-requests-poison "$name"; then
    pass "poison : message dans inference-requests-poison après $(( SECONDS - start )) s"
    (( SECONDS - start >= 120 )) && pass "poison : délai cohérent avec 5 tentatives espacées de 30 s" \
      || fail "poison : arrivé trop tôt pour 5 tentatives (vérifier host.json)"
  else
    fail "poison : aucun message dans la file poison après $TIMEOUT_POISON s"
  fi
  restore_api_url
  queue_has inference-requests "$name" && fail "poison : message encore dans inference-requests" \
    || pass "poison : inference-requests vidée de ce message"
  blob_exists output "$name.json" && fail "poison : output/$name.json écrit à tort" || pass "poison : rien dans output/"
  in_recent "$name" && fail "poison : document présent dans Cosmos DB" || pass "poison : aucun document Cosmos DB"
  echo "  détail des 5 tentatives (App Insights appi-$EQ, quelques minutes de délai d'ingestion) :"
  echo "    traces | where message has \"$name\" | project timestamp, severityLevel, message | order by timestamp asc"
}

for t in "${TESTS[@]}"; do
  case $t in
    valide|invalide|poison) "test_$t" ;;
    *) echo "test inconnu : $t (valide, invalide ou poison)"; exit 2 ;;
  esac
done

echo; echo "== Bilan"
printf '  %s\n' "${RESULTS[@]}"
NB_FAIL=$(printf '%s\n' "${RESULTS[@]}" | grep -c '^FAIL' || true)
if [ "$NB_FAIL" -eq 0 ]; then echo "TOUS LES TESTS PASSENT (${#RESULTS[@]} vérifications)"; else echo "$NB_FAIL ÉCHEC(S) sur ${#RESULTS[@]} vérifications"; exit 1; fi
