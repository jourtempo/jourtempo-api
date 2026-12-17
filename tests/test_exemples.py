"""Essais hors ligne des exemples Python, Home Assistant et Jeedom, à des heures simulées (heure de Paris).

python -m unittest discover -s tests   (Jeedom : PHP 7.4+ dans le PATH, sinon l'essai est sauté)
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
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
# Fichier réellement servi le 17/12/2026 à 15 h (extrait) : il contient le bleu du 18 et expire le 18 à midi.
REEL17 = {"perime_apres": "2026-12-18T12:00:00+01:00", "collecte_le": "2026-12-17T09:35:13+01:00", "aujourdhui": {"date": "2026-12-17", "code": "blanc"},
          "demain": {"date": "2026-12-18", "code": "bleu"},
          "calendrier": {"2026-12-16": "blanc", "2026-12-17": "blanc", "2026-12-18": "bleu"},
          "saison": {"compteurs": {"rouge": {"restants": 18}, "blanc": {"restants": 25}}}}
# (données, heure de Paris, aujourd'hui facturé, demain facturé)
CAS = [
    (REEL17, "2026-12-18T11:59:59+01:00", "bleu", "inconnu"),
    (REEL17, "2026-12-18T12:00:00+01:00", "inconnu", "inconnu"),  # échéance : périmé, même calendrier
    (RECRIT, "2026-12-18T00:05:00+01:00", "blanc", "bleu"),
    (RECRIT, "2026-12-18T05:59:00+01:00", "blanc", "bleu"),
    (RECRIT, "2026-12-18T06:00:00+01:00", "bleu", "inconnu"),
    (ETE, "2027-03-28T05:59:00+02:00", "bleu", "blanc"),
    (ETE, "2027-03-28T06:30:00+02:00", "blanc", "inconnu"),
    (HIVER, "2027-10-31T05:30:00+01:00", "bleu", "blanc"),
    (HIVER, "2027-10-31T06:00:00+01:00", "blanc", "inconnu"),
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
        compteurs = {c["name"]: c for bloc in conf["template"] for c in bloc.get("sensor", []) if "availability" in c}
        binaires = {c["name"]: c for bloc in conf["template"] for c in bloc.get("binary_sensor", [])}
        paris = ZoneInfo("Europe/Paris")
        for donnees, iso, aujourdhui, demain in CAS:
            etats = {"sensor.tempo_donnees": {"calendrier": donnees.get("calendrier"),
                                              "perime_apres": donnees.get("perime_apres"), "saison": None}}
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
                for nom, valeur in (("Tempo aujourd'hui rouge", aujourdhui), ("Tempo demain rouge", demain)):
                    binaire = binaires[nom]
                    dispo = env.from_string(binaire["availability"]).render().strip()
                    self.assertEqual(dispo, "False" if valeur == "inconnu" else "True", nom + " : inconnu n'est pas « off »")
                    if valeur != "inconnu":
                        self.assertEqual(env.from_string(binaire["state"]).render().strip(), str(valeur == "rouge"), nom)
                compteur = compteurs["Tempo rouges restants"]
                etats["sensor.tempo_donnees"]["saison"] = donnees.get("saison")
                dispo = env.from_string(compteur["availability"]).render().strip()
                attendu = "True" if aujourdhui != "inconnu" and donnees.get("saison") else "False"
                self.assertEqual(dispo, attendu, "compteur rouge")


def _php(source, iso, memoire=None):
    commande = ["php", str(RACINE / "tests" / "jeedom.php"), str(source), iso] + ([str(memoire)] if memoire else [])
    sortie = subprocess.run(commande, capture_output=True, text=True, timeout=30)
    assert sortie.returncode == 0, sortie.stderr + sortie.stdout
    return json.loads(sortie.stdout.strip().splitlines()[-1])


@unittest.skipUnless(shutil.which("php"), "PHP absent")
class ExempleJeedom(unittest.TestCase):
    def test_bloc_code(self):
        for donnees, iso, aujourdhui, demain in CAS:
            with tempfile.TemporaryDirectory() as dossier, self.subTest(iso):
                source = Path(dossier) / "tempo.json"
                source.write_text(json.dumps(donnees), encoding="utf-8")
                self.assertEqual(_php(source, iso), {"Aujourdhui": aujourdhui, "Demain": demain})

    def test_panne_derniere_reponse_gardee_jusqu_a_l_echeance(self):
        with tempfile.TemporaryDirectory() as dossier:
            source, memoire = Path(dossier) / "tempo.json", Path(dossier) / "memoire.json"
            source.write_text(json.dumps(REEL17), encoding="utf-8")
            self.assertEqual(_php(source, "2026-12-17T18:05:00+01:00", memoire), {"Aujourdhui": "blanc", "Demain": "bleu"})
            # 18/12 à 6 h : jourtempo.fr ne répond plus, la réponse gardée sert encore
            self.assertEqual(_php("panne", "2026-12-18T06:00:00+01:00", memoire), {"Aujourdhui": "bleu", "Demain": "inconnu"})
            # une réponse au calendrier vide ne remplace pas la réponse gardée
            source.write_text(json.dumps({**REEL17, "calendrier": {}}), encoding="utf-8")
            self.assertEqual(_php(source, "2026-12-18T11:10:00+01:00", memoire), {"Aujourdhui": "bleu", "Demain": "inconnu"})
            # un relevé plus ancien (encore valable) ne remplace pas la réponse gardée
            source.write_text(json.dumps({**REEL17, "collecte_le": "2026-12-16T11:00:00+01:00",
                                          "calendrier": {"2026-12-18": "rouge"}}), encoding="utf-8")
            self.assertEqual(_php(source, "2026-12-18T11:20:00+01:00", memoire), {"Aujourdhui": "bleu", "Demain": "inconnu"})
            # midi : échéance passée, plus rien de garanti
            self.assertEqual(_php("panne", "2026-12-18T12:00:00+01:00", memoire), {"Aujourdhui": "inconnu", "Demain": "inconnu"})


@unittest.skipUnless(shutil.which("lua") or shutil.which("lua5.4"), "Lua absent")
class ExempleDomoticz(unittest.TestCase):
    def test_script_dzvents(self):
        lua = shutil.which("lua") or shutil.which("lua5.4")
        sortie = subprocess.run([lua, "tests/domoticz.lua"], cwd=RACINE, capture_output=True, text=True, timeout=30,
                                env={**os.environ, "TZ": "Europe/Paris"})
        self.assertEqual(sortie.returncode, 0, sortie.stdout + sortie.stderr)


@unittest.skipUnless(shutil.which("sh"), "sh absent")
class ExempleShell(unittest.TestCase):
    """Lance shell/tempo.sh avec un faux curl : sortie lisible et codes de sortie (0, 1 injoignable, 2 illisible)."""

    def lancer(self, contenu, curl_ok=True):
        with tempfile.TemporaryDirectory() as dossier:
            d = Path(dossier)
            (d / "reponse.json").write_text(contenu, encoding="utf-8")
            (d / "curl").write_text("#!/bin/sh\n" + (f'cat "{(d / "reponse.json").as_posix()}"\n' if curl_ok else "exit 22\n"),
                                    encoding="utf-8", newline="\n")
            (d / "python3").write_text(f'#!/bin/sh\nexec "{Path(sys.executable).as_posix()}" "$@"\n', encoding="utf-8",
                                       newline="\n")
            for f in ("curl", "python3"):
                os.chmod(d / f, 0o755)
            env = {**os.environ, "PATH": d.as_posix() + os.pathsep + os.environ.get("PATH", "")}
            return subprocess.run(["sh", str(RACINE / "shell" / "tempo.sh")], capture_output=True, text=True, env=env,
                                  timeout=60)

    def test_codes_de_sortie(self):
        ok = self.lancer(json.dumps({**REEL17, "perime_apres": "2099-01-01T00:00:00+01:00"}))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        lignes = ok.stdout.split()
        self.assertEqual(lignes[0::2], ["aujourdhui", "demain"])
        self.assertTrue(set(lignes[1::2]) <= {"bleu", "blanc", "rouge", "inconnu"})
        self.assertEqual(self.lancer("", curl_ok=False).returncode, 1)
        self.assertEqual(self.lancer("<html>maintenance</html>").returncode, 2)


if __name__ == "__main__":
    unittest.main()
