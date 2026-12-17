#!/bin/sh
# Couleur Tempo facturée aujourd'hui et demain (API gratuite Jour Tempo, données RTE).
# Doc : https://jourtempo.fr/api/
# Le jour Tempo va de 6 h à 6 h (heure de Paris) : entre minuit et 6 h, on facture encore la couleur de la veille.
# L'API change de date peu après minuit : on cherche donc la date du jour facturé dans « calendrier ».
API="${JOURTEMPO_API:-https://jourtempo.fr/api/v1}"
UA="mon-script-tempo/1.0"

# Avec python3 (3.9 ou plus) :
if ! json=$(curl -fsS --max-time 10 -A "$UA" "$API/tempo.json"); then
  echo "Jour Tempo injoignable" >&2
  exit 1
fi
printf '%s' "$json" | python3 -c '
import json, sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
d = json.load(sys.stdin)
maintenant = datetime.now(timezone.utc)
try:
    valable = maintenant < datetime.fromisoformat(d["perime_apres"])
except (KeyError, TypeError, ValueError):
    valable = False
paris = maintenant.astimezone(ZoneInfo("Europe/Paris")).replace(tzinfo=None)  # heure affichée à Paris
jour = (paris - timedelta(hours=6)).date()  # jour Tempo facturé (de 6 h à 6 h)
for nom, date in (("aujourdhui", jour), ("demain", jour + timedelta(days=1))):
    code = (d.get("calendrier") or {}).get(date.isoformat())
    print(nom, code if valable and code in ("bleu", "blanc", "rouge") else "inconnu")
'

# Avec jq : couleur de demain telle que publiée (date du calendrier, sans la règle de 6 h)
# curl -fsS -A "$UA" "$API/tempo.json" | jq -r '.demain.code'

# Historique (CSV : date,couleur,saison) : nombre de jours rouges depuis 2014
if csv=$(curl -fsS --max-time 30 -A "$UA" "$API/tempo-historique.csv"); then
  printf '%s\n' "$csv" | grep -c ',rouge,'
else
  echo "historique injoignable" >&2
fi
