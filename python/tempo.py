"""Couleur Tempo facturée aujourd'hui et demain (API gratuite Jour Tempo, données RTE).
Python 3, sans bibliothèque à installer : python tempo.py — Doc : https://jourtempo.fr/api/

Le jour Tempo va de 6 h à 6 h (heure de Paris) : entre minuit et 6 h, on facture encore la couleur de la veille.
L'API, elle, change de date peu après minuit : on cherche donc la date du jour facturé dans « calendrier ».
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

API = os.environ.get("JOURTEMPO_API", "https://jourtempo.fr/api/v1")
COULEURS = ("bleu", "blanc", "rouge")


def _dernier_dimanche(annee, mois):
    """Changement d'heure en Europe : dernier dimanche de mars ou d'octobre, à 1 h UTC."""
    d = datetime(annee, mois, 31, 1, tzinfo=timezone.utc)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def jour_facture(maintenant):
    """Date du jour Tempo en cours (de 6 h à 6 h, heure de Paris), sans base de fuseaux horaires."""
    t = maintenant.astimezone(timezone.utc)
    ete = _dernier_dimanche(t.year, 3) <= t < _dernier_dimanche(t.year, 10)
    paris = t + timedelta(hours=2 if ete else 1)  # heure affichée à Paris
    return (paris - timedelta(hours=6)).date()


def couleurs(tempo, maintenant):
    """(aujourd'hui, demain) facturés : 'bleu', 'blanc', 'rouge' ou 'inconnu' (donnée absente ou périmée)."""
    try:
        valable = maintenant < datetime.fromisoformat(tempo["perime_apres"])
    except (KeyError, TypeError, ValueError):
        valable = False  # sans date de validité lisible (avec fuseau), rien n'est garanti
    if not valable:
        return "inconnu", "inconnu"
    jour = jour_facture(maintenant)

    def couleur(date):
        code = (tempo.get("calendrier") or {}).get(date.isoformat())
        return code if code in COULEURS else "inconnu"

    return couleur(jour), couleur(jour + timedelta(days=1))


def lire(fichier="tempo.json"):
    """Réponse de l'API, ou None si elle est injoignable ou illisible."""
    req = urllib.request.Request(f"{API}/{fichier}", headers={"User-Agent": "mon-script-tempo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)
    except (OSError, ValueError) as erreur:
        print("Jour Tempo injoignable :", erreur)
        return None


if __name__ == "__main__":
    tempo = lire() or {}
    aujourdhui, demain = couleurs(tempo, datetime.now(timezone.utc))
    print("Aujourd'hui :", aujourdhui)
    print("Demain :", demain)
    rouges = ((tempo.get("saison") or {}).get("compteurs") or {}).get("rouge", {}).get("restants")
    print("Rouges restants :", rouges if aujourdhui != "inconnu" else "inconnu")
    print(tempo.get("attribution", "Couleurs Tempo : RTE, via Jour Tempo (https://jourtempo.fr)"))
