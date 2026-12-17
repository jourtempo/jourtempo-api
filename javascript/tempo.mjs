// Couleur Tempo facturée aujourd'hui et demain (API gratuite Jour Tempo, données RTE).
// Navigateur ou Node 18+ : node tempo.mjs   — Doc : https://jourtempo.fr/api/
// Le jour Tempo va de 6 h à 6 h (heure de Paris) : entre minuit et 6 h, on facture encore la couleur de la veille.
// L'API, elle, change de date peu après minuit : on cherche donc la date du jour facturé dans « calendrier ».
const API = (globalThis.process?.env?.JOURTEMPO_API) || "https://jourtempo.fr/api/v1";
const COULEURS = ["bleu", "blanc", "rouge"];

// Date (AAAA-MM-JJ) du jour Tempo en cours, plus `decalage` jours : on retire 6 h à l'heure AFFICHÉE à Paris
// (pas au temps écoulé, sinon l'erreur est d'une heure les nuits de changement d'heure).
export function jourFacture(maintenant = new Date(), decalage = 0) {
  const paris = maintenant.toLocaleString("sv-SE", { timeZone: "Europe/Paris" }); // « 2026-12-18 03:00:00 »
  const d = new Date(paris.replace(" ", "T") + "Z");
  d.setUTCHours(d.getUTCHours() - 6 + 24 * decalage);
  return d.toISOString().slice(0, 10);
}

// [aujourd'hui, demain] facturés : "bleu", "blanc", "rouge" ou "inconnu" (donnée absente ou périmée).
export function couleurs(tempo, maintenant = new Date()) {
  const limite = Date.parse(tempo?.perime_apres);
  if (!/(Z|[+-]\d\d:\d\d)$/.test(tempo?.perime_apres ?? "") || !(maintenant.getTime() < limite)) {
    return ["inconnu", "inconnu"]; // au-delà de perime_apres (ou sans elle), la donnée n'est plus vraie
  }
  const couleur = (jour) => (COULEURS.includes(tempo.calendrier?.[jour]) ? tempo.calendrier[jour] : "inconnu");
  return [couleur(jourFacture(maintenant, 0)), couleur(jourFacture(maintenant, 1))];
}

if (!globalThis.JOURTEMPO_TEST) {
  let tempo = {};
  try {
    const reponse = await fetch(`${API}/tempo.json`, { signal: AbortSignal.timeout(10000) });
    if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
    tempo = await reponse.json();
  } catch (erreur) {
    console.log("Jour Tempo injoignable :", erreur.message);
  }
  const [aujourdhui, demain] = couleurs(tempo);
  console.log("Aujourd'hui :", aujourdhui);
  console.log("Demain :", demain);
  console.log("Rouges restants :", aujourdhui === "inconnu" ? "inconnu" : tempo.saison?.compteurs?.rouge?.restants);
  console.log(tempo.attribution ?? "Couleurs Tempo : RTE, via Jour Tempo (https://jourtempo.fr)");
}
