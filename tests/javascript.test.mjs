// Essai hors ligne de javascript/tempo.mjs à des heures simulées. node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

globalThis.JOURTEMPO_TEST = true; // n'interroge pas l'API à l'import
const { couleurs } = await import("../javascript/tempo.mjs");

// Mêmes cas que tests/test_exemples.py.
const RECRIT = {
  perime_apres: "2026-12-19T12:00:00+01:00",
  aujourdhui: { date: "2026-12-18", code: "bleu" }, demain: { date: "2026-12-19", code: "inconnu" },
  calendrier: { "2026-12-16": "blanc", "2026-12-17": "blanc", "2026-12-18": "bleu" },
};
const ETE = { perime_apres: "2027-03-29T12:00:00+02:00", calendrier: { "2027-03-27": "bleu", "2027-03-28": "blanc" } };
const HIVER = { perime_apres: "2027-11-01T12:00:00+01:00", calendrier: { "2027-10-30": "bleu", "2027-10-31": "blanc" } };
const { perime_apres: _, ...SANS } = RECRIT;
// Fichier réellement servi le 17/12/2026 à 15 h (extrait) : il contient le bleu du 18 et expire le 18 à midi.
const REEL17 = { perime_apres: "2026-12-18T12:00:00+01:00", calendrier: { "2026-12-16": "blanc", "2026-12-17": "blanc", "2026-12-18": "bleu" } };
const CAS = [
  [REEL17, "2026-12-18T11:59:59+01:00", "bleu", "inconnu"],
  [REEL17, "2026-12-18T12:00:00+01:00", "inconnu", "inconnu"],
  [RECRIT, "2026-12-18T00:05:00+01:00", "blanc", "bleu"],
  [RECRIT, "2026-12-18T05:59:00+01:00", "blanc", "bleu"],
  [RECRIT, "2026-12-18T06:00:00+01:00", "bleu", "inconnu"],
  [ETE, "2027-03-28T05:59:00+02:00", "bleu", "blanc"],
  [ETE, "2027-03-28T06:30:00+02:00", "blanc", "inconnu"],
  [HIVER, "2027-10-31T05:30:00+01:00", "bleu", "blanc"],
  [HIVER, "2027-10-31T06:00:00+01:00", "blanc", "inconnu"],
  [SANS, "2026-12-18T08:00:00+01:00", "inconnu", "inconnu"],
];

test("couleur facturée à chaque heure, changements d'heure et péremption compris", () => {
  for (const [donnees, iso, aujourdhui, demain] of CAS) {
    assert.deepEqual(couleurs(donnees, new Date(iso)), [aujourdhui, demain], iso);
  }
});

test("les exemples envoient un User-Agent ou passent par un client qui en a un", () => {
  for (const f of ["python/tempo.py", "python/historique.py", "shell/tempo.sh", "esp32/jourtempo_esp32.ino", "jeedom/scenario-code.php"]) {
    assert.match(readFileSync(new URL(`../${f}`, import.meta.url), "utf8"), /User-Agent|setUserAgent|-A "\$UA"/, f);
  }
});
