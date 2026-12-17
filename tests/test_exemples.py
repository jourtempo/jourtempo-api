"""Essais hors ligne des exemples Python, Home Assistant et Jeedom, à des heures simulées (heure de Paris).

python -m unittest discover -s tests   (Jeedom : PHP 7.4+ dans le PATH, sinon l'essai est sauté)
"""
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]

# Fichier réécrit peu après minuit le 18/12/2026 : aujourdhui = le 18, mais on facture encore le 17 jusqu'à 6 h.
RECRIT = {
    "perime_apres": "2026-12-19T12:00:00+01:00",
    "aujourdhui": {"date": "2026-12-18", "code": "bleu"}, "demain": {"date": "2026-12-19", "code": "inconnu"},
    "calendrier": {"2026-12-16": "blanc", "2026-12-17": "blanc", "2026-12-18": "bleu"},
}
ETE = {"perime_apres": "2027-03-29T12:00:00+02:00", "aujourdhui": {"date": "2027-03-28", "code": "blanc"},
       "demain": {"date": "2027-03-29", "code": "inconnu"}, "calendrier": {"2027-03-27": "bleu", "2027-03-28": "blanc"}}
HIVER = {"perime_apres": "2027-11-01T12:00:00+01:00", "aujourdhui": {"date": "2027-10-31", "code": "blanc"},
         "demain": {"date": "2027-11-01", "code": "inconnu"}, "calendrier": {"2027-10-30": "bleu", "2027-10-31": "blanc"}}
# (données, heure de Paris, aujourd'hui facturé, demain facturé)
CAS = [
    (RECRIT, "2026-12-18T00:05:00+01:00", "blanc", "bleu"),
    (RECRIT, "2026-12-18T05:59:00+01:00", "blanc", "bleu"),
    (RECRIT, "2026-12-18T06:00:00+01:00", "bleu", "inconnu"),
    (ETE, "2027-03-28T05:59:00+02:00", "bleu", "blanc"),
    (ETE, "2027-03-28T06:30:00+02:00", "blanc", "inconnu"),
    (HIVER, "2027-10-31T05:30:00+01:00", "bleu", "blanc"),
    (HIVER, "2027-10-31T06:00:00+01:00", "blanc", "inconnu"),
    (RECRIT, "2026-12-19T12:01:00+01:00", "inconnu", "inconnu"),  # périmé
    ({k: v for k, v in RECRIT.items() if k != "perime_apres"}, "2026-12-18T08:00:00+01:00", "inconnu", "inconnu"),
]


class ExemplePython(unittest.TestCase):
    def test_couleur_facturee(self):
        spec = importlib.util.spec_from_file_location("exemple_tempo", RACINE / "python" / "tempo.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for donnees, iso, aujourdhui, demain in CAS:
            with self.subTest(iso):
                self.assertEqual(module.couleurs(donnees, datetime.fromisoformat(iso)), (aujourdhui, demain))


class ExempleHomeAssistant(unittest.TestCase):
    """Rend les modèles de configuration.yaml avec jinja2 et les fonctions de Home Assistant utiles ici."""

    def test_capteurs_factures(self):
        import jinja2
        import yaml
        from zoneinfo import ZoneInfo

        conf = yaml.safe_load((RACINE / "home-assistant" / "configuration.yaml").read_text(encoding="utf-8"))
        capteurs = {c["name"]: c["state"] for bloc in conf["template"] for c in bloc.get("sensor", [])}
        binaires = {c["name"]: c for bloc in conf["template"] for c in bloc.get("binary_sensor", [])}
        paris = ZoneInfo("Europe/Paris")
        for donnees, iso, aujourdhui, demain in CAS:
            etats = {"sensor.tempo_donnees": {"calendrier": donnees.get("calendrier"),
                                              "perime_apres": donnees.get("perime_apres")}}
            maintenant = datetime.fromisoformat(iso).astimezone(paris)  # now() de Home Assistant : fuseau Paris
            valeurs = {}

            def as_datetime(v, defaut=None):
                try:
                    return datetime.fromisoformat(v)
                except (TypeError, ValueError):
                    return defaut

            env = jinja2.Environment()
            env.globals.update(now=lambda: maintenant, timedelta=timedelta, as_datetime=as_datetime,
                               state_attr=lambda e, a: (etats.get(e) or {}).get(a),
                               states=lambda e: valeurs.get(e, "unknown"),
                               is_state=lambda e, v: valeurs.get(e) == v)
            env.globals["none"] = None
            valeurs["sensor.tempo_aujourd_hui"] = env.from_string(capteurs["Tempo aujourd'hui"]).render().strip()
            valeurs["sensor.tempo_demain"] = env.from_string(capteurs["Tempo demain"]).render().strip()
            with self.subTest(iso):
                self.assertEqual((valeurs["sensor.tempo_aujourd_hui"], valeurs["sensor.tempo_demain"]),
                                 (aujourdhui, demain))
                rouge = binaires["Tempo aujourd'hui rouge"]
                dispo = env.from_string(rouge["availability"]).render().strip()
                self.assertEqual(dispo, "False" if aujourdhui == "inconnu" else "True", "inconnu n'est pas « off »")


@unittest.skipUnless(shutil.which("php"), "PHP absent")
class ExempleJeedom(unittest.TestCase):
    def test_bloc_code(self):
        for donnees, iso, aujourdhui, demain in CAS:
            with tempfile.TemporaryDirectory() as dossier, self.subTest(iso):
                source = Path(dossier) / "tempo.json"
                source.write_text(json.dumps(donnees), encoding="utf-8")
                sortie = subprocess.run(["php", str(RACINE / "tests" / "jeedom.php"), str(source), iso],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(sortie.returncode, 0, sortie.stderr + sortie.stdout)
                self.assertEqual(json.loads(sortie.stdout.strip().splitlines()[-1]),
                                 {"Aujourdhui": aujourdhui, "Demain": demain})


if __name__ == "__main__":
    unittest.main()
