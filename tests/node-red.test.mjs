// Exécute la vraie fonction « Tempo colours » de node-red/flow.json avec une heure simulée.
// node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const flux = JSON.parse(readFileSync(new URL("../node-red/flow.json", import.meta.url), "utf8"));
const fonction = flux.find((n) => n.type === "function");

function noeud(code = fonction.func) {
  const memoire = new Map();
  const flow = { get: (k) => memoire.get(k), set: (k, v) => memoire.set(k, v) };
  const node = { status: () => {} };
  const executer = new Function("msg", "flow", "node", code);
  return (msg) => executer(msg, flow, node);
}
const reponse = (payload) => ({ topic: "", statusCode: 200, payload });
const tic = () => ({ topic: "jourtempo-tick" });
const sortie = (r) => (r === null ? null : r[0] ? r[0].payload : r[1].payload);

// Fichier réécrit peu après minuit le 18/12/2026 : aujourdhui = le 18, mais on facture encore le 17 jusqu'à 6 h.
const RECRIT = {
  perime_apres: "2026-12-19T12:00:00+01:00",
  aujourdhui: { date: "2026-12-18", code: "bleu" }, demain: { date: "2026-12-19", code: "inconnu" },
  calendrier: { "2026-12-16": "blanc", "2026-12-17": "blanc", "2026-12-18": "bleu" },
  saison: { compteurs: { rouge: { restants: 18 } } },
};

test("18/12 à 0 h 05, fichier réécrit : blanc facturé, bleu à 6 h", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T00:05:00+01:00") });
  const p = sortie(noeud()(reponse(RECRIT)));
  assert.equal(p.today, "blanc");
  assert.equal(p.tomorrow, "bleu");
  assert.equal(p.today_date, "2026-12-17");
});

test("le tic de chaque minute fait basculer à 6 h pile, sans nouvelle requête", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T05:50:00+01:00") });
  const n = noeud();
  assert.equal(sortie(n(reponse(RECRIT))).today, "blanc");
  t.mock.timers.setTime(Date.parse("2026-12-18T05:59:00+01:00"));
  assert.equal(n(tic()), null, "rien de changé : aucun message");
  t.mock.timers.setTime(Date.parse("2026-12-18T06:00:00+01:00"));
  const p = sortie(n(tic()));
  assert.equal(p.today, "bleu");
  assert.equal(p.tomorrow, "inconnu");
  assert.equal(p.today_date, "2026-12-18");
});

test("le flux contient le tic de chaque minute, relié à la fonction, et une seule requête toutes les 30 minutes", () => {
  const tick = flux.find((n) => n.type === "inject" && n.topic === "jourtempo-tick");
  assert.ok(tick, "nœud inject du tic");
  assert.equal(tick.crontab, "* * * * *", "calé sur la seconde 0 de chaque minute");
  assert.deepEqual(tick.props, [{ p: "topic", vt: "str" }]);
  assert.deepEqual(tick.wires, [[fonction.id]]);
  const http = flux.filter((n) => n.type === "inject" && n.wires[0].some((id) => flux.find((x) => x.id === id)?.type === "http request"));
  assert.equal(http.length, 1, "un inject relié à la requête");
  assert.equal(http[0].repeat, "1800");
  const requete = flux.find((n) => n.type === "http request");
  assert.deepEqual(requete.wires, [[fonction.id]]);
});

test("passage à l'heure d'été (28/03/2027) : 6 h 30 facture déjà le 28", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2027-03-28T06:30:00+02:00") });
  const d = { perime_apres: "2027-03-29T12:00:00+02:00", aujourdhui: { date: "2027-03-28", code: "blanc" },
    demain: { date: "2027-03-29", code: "inconnu" }, calendrier: { "2027-03-27": "bleu", "2027-03-28": "blanc" } };
  assert.equal(sortie(noeud()(reponse(d))).today, "blanc");
});

test("retour à l'heure d'hiver (31/10/2027) : 5 h 30 facture encore le 30", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2027-10-31T05:30:00+01:00") });
  const d = { perime_apres: "2027-11-01T12:00:00+01:00", aujourdhui: { date: "2027-10-31", code: "blanc" },
    demain: { date: "2027-11-01", code: "inconnu" }, calendrier: { "2027-10-30": "bleu", "2027-10-31": "blanc" } };
  const p = sortie(noeud()(reponse(d)));
  assert.equal(p.today, "bleu");
  assert.equal(p.tomorrow, "blanc");
});

// Fichier réellement servi le 17/12/2026 à 15 h (extrait) : il contient le bleu du 18 et expire le 18 à midi.
const REEL17 = { perime_apres: "2026-12-18T12:00:00+01:00", aujourdhui: { date: "2026-12-17", code: "blanc" },
  demain: { date: "2026-12-18", code: "bleu" }, calendrier: { "2026-12-16": "blanc", "2026-12-17": "blanc", "2026-12-18": "bleu" } };

test("donnée périmée : bleu à 11:59:59, sortie 2 dès midi (le tic suffit), jamais l'ancienne couleur", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T11:59:59+01:00") });
  const n = noeud();
  const p = sortie(n(reponse(REEL17)));
  assert.equal(p.today, "bleu");
  assert.equal(p.tomorrow_date, "2026-12-19");
  t.mock.timers.setTime(Date.parse("2026-12-18T12:00:00+01:00"));
  const r = n(tic());
  assert.equal(r[0], null);
  assert.equal(r[1].payload.today, "inconnu");
  assert.equal(n(tic()), null, "même erreur : pas de second message");
});

test("une réponse déjà périmée ne remplace pas une réponse encore valable", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T12:01:00+01:00") });
  const n = noeud();
  n(reponse(RECRIT)); // valable jusqu'au 19 à midi
  const p = sortie(n(reponse(REEL17))); // ancienne réponse, périmée depuis midi
  assert.equal(p.today, "bleu");
  assert.equal(p.from_cache, true);
  assert.match(p.warning, /expired/);
});

test("panne après une bonne réponse : la réponse sert jusqu'à sa péremption, l'avertissement reste sur les tics", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T05:50:00+01:00") });
  const n = noeud();
  n(reponse(RECRIT));
  const p = sortie(n({ topic: "", error: { message: "ETIMEDOUT" } }));
  assert.equal(p.today, "blanc");
  assert.equal(p.from_cache, true);
  t.mock.timers.setTime(Date.parse("2026-12-18T06:00:00+01:00"));
  const q = sortie(n(tic()));
  assert.equal(q.today, "bleu");
  assert.equal(q.from_cache, true);
  assert.match(q.warning, /ETIMEDOUT/);
  t.mock.timers.setTime(Date.parse("2026-12-18T06:10:00+01:00"));
  const r = sortie(n(reponse(RECRIT)));
  assert.equal(r.from_cache, false);
  assert.equal(r.warning, null);
});

test("un calendrier vide ou une réponse plus ancienne ne remplacent pas la bonne réponse", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T08:00:00+01:00") });
  const n = noeud();
  n(reponse({ ...RECRIT, collecte_le: "2026-12-18T00:01:00+01:00" }));
  for (const mauvaise of [{ ...RECRIT, calendrier: {} }, { ...RECRIT, calendrier: [] },
    { ...RECRIT, perime_apres: "2026-12-18T08:01:00+01:00", collecte_le: "2026-12-17T11:00:00+01:00" }]) {
    const p = sortie(n(reponse(mauvaise)));
    assert.equal(p.today, "bleu");
    assert.equal(p.from_cache, true);
  }
  t.mock.timers.setTime(Date.parse("2026-12-18T08:02:00+01:00"));
  assert.equal(sortie(n(reponse({ ...RECRIT, collecte_le: "2026-12-18T08:01:00+01:00" }))).today, "bleu");
});

test("erreur à 5 h 59 puis tic à 6 h : le même « inconnu » n'est publié qu'une fois", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T05:59:00+01:00") });
  const n = noeud();
  const r = n({ topic: "", error: { message: "ETIMEDOUT" } });
  assert.equal(r[1].payload.today, "inconnu");
  t.mock.timers.setTime(Date.parse("2026-12-18T06:00:00+01:00"));
  assert.equal(n(tic()), null);
});

test("échéance impossible ou calendrier sans le jour facturé : la bonne réponse reste", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse("2026-12-18T08:00:00+01:00") });
  const n = noeud();
  n(reponse(RECRIT));
  for (const mauvaise of [{ ...RECRIT, perime_apres: "2027-02-30T12:00:00+01:00", calendrier: { "2026-12-18": "rouge" } },
    { ...RECRIT, calendrier: { "2026-12-17": "rouge" } }]) {
    const p = sortie(n(reponse(mauvaise)));
    assert.equal(p.today, "bleu");
    assert.equal(p.warning, "invalid data");
  }
});

