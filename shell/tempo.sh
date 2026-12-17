#!/bin/sh
# Couleur Tempo facturée aujourd'hui et demain (API gratuite Jour Tempo, données RTE).
# Doc : https://jourtempo.fr/api/
# Le jour Tempo va de 6 h à 6 h (heure de Paris) : entre minuit et 6 h, on facture encore la couleur de la veille.
# L'API change de date peu après minuit : on cherche donc la date du jour facturé dans « calendrier ».
# Il faut python3 (3.9 ou plus) et la base des fuseaux horaires (présente sur Linux et macOS ; sinon : pip install tzdata).
# Code de sortie : 0 si les couleurs sont lues, 1 si jourtempo.fr est injoignable, 2 si la réponse est illisible.
API="${JOURTEMPO_API:-https://jourtempo.fr/api/v1}"
UA="mon-script-tempo/1.0"

if ! json=$(curl -fsS --max-time 10 -A "$UA" "$API/tempo.json"); then
  echo "Jour Tempo injoignable" >&2
  exit 1
fi
printf '%s' "$json" | python3 -c '
import json, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
try:
    d = json.load(sys.stdin)
    paris = ZoneInfo("Europe/Paris")
except Exception as erreur:
    sys.exit("réponse illisible : %s" % erreur)
maintenant = datetime.now(timezone.utc)
try:
    valable = maintenant < datetime.fromisoformat(d["perime_apres"])
except (KeyError, TypeError, ValueError):
    valable = False  # sans date de validité lisible (avec fuseau), rien n est garanti
heure = maintenant.astimezone(paris).replace(tzinfo=None)  # heure affichée à Paris
jour = (heure - timedelta(hours=6)).date()  # jour Tempo facturé (de 6 h à 6 h)
calendrier = d.get("calendrier") if isinstance(d.get("calendrier"), dict) else {}
for nom, date in (("aujourdhui", jour), ("demain", jour + timedelta(days=1))):
    code = calendrier.get(date.isoformat())
    print(nom, code if valable and code in ("bleu", "blanc", "rouge") else "inconnu")
' || exit 2

# Avec jq : couleur de demain telle que publiée (date du calendrier, sans la règle de 6 h)
# curl -fsS -A "$UA" "$API/tempo.json" | jq -r '.demain.code'

# Historique (CSV : date,couleur,saison) : nombre de jours rouges depuis 2014, dans un script à part si vous
# l'appelez souvent (un appel toutes les 10 minutes au plus, par fichier).
# curl -fsS --max-time 30 -A "$UA" "$API/tempo-historique.csv" | grep -c ',rouge,'
