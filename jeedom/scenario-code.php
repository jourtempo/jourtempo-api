// Bloc « Code » d'un scénario Jeedom : couleur Tempo facturée (API gratuite Jour Tempo, données RTE).
// Doc : https://jourtempo.fr/api/ — voir README.md pour le virtuel et la programmation.
// Le jour Tempo va de 6 h à 6 h (heure de Paris) : entre minuit et 6 h, on facture encore la couleur de la veille.
// L'API change de date peu après minuit : on cherche donc la date du jour facturé dans « calendrier ».
$paris = new DateTimeZone('Europe/Paris');
$maintenant = isset($maintenant) ? $maintenant : new DateTimeImmutable('now', $paris); // (heure imposée : essais)
$source = isset($source) ? $source : 'https://jourtempo.fr/api/v1/tempo.json';
$contexte = stream_context_create(array('http' => array('timeout' => 10, 'header' => "User-Agent: jeedom-scenario-tempo/1.0\r\n")));
$json = @file_get_contents($source, false, $contexte);
$tempo = $json ? json_decode($json, true) : null;
$limite = (is_array($tempo) && isset($tempo['perime_apres']) && is_string($tempo['perime_apres']))
  ? DateTimeImmutable::createFromFormat(DATE_ATOM, $tempo['perime_apres']) : false;
if (!$limite || $maintenant >= $limite || !isset($tempo['calendrier']) || !is_array($tempo['calendrier'])) {
  // Pas de réponse, ou donnée périmée : « inconnu » plutôt qu'une ancienne couleur.
  cmd::byString('#[Maison][Tempo][Aujourdhui]#')->event('inconnu');
  cmd::byString('#[Maison][Tempo][Demain]#')->event('inconnu');
  $scenario->setLog('Jour Tempo : pas de donnée valable, couleurs inconnues');
  return;
}
// Heure affichée à Paris, moins 6 h : la date du jour Tempo facturé (juste aussi les nuits de changement d'heure).
$jour = new DateTimeImmutable($maintenant->setTimezone($paris)->format('Y-m-d H:i:s'), new DateTimeZone('UTC'));
$jour = $jour->modify('-6 hours');
$couleur = function ($date) use ($tempo) {
  $code = isset($tempo['calendrier'][$date]) ? $tempo['calendrier'][$date] : null;
  return in_array($code, array('bleu', 'blanc', 'rouge'), true) ? $code : 'inconnu';
};
$aujourdhui = $couleur($jour->format('Y-m-d'));
$demain = $couleur($jour->modify('+1 day')->format('Y-m-d'));
cmd::byString('#[Maison][Tempo][Aujourdhui]#')->event($aujourdhui);
cmd::byString('#[Maison][Tempo][Demain]#')->event($demain);
$scenario->setLog('Jour Tempo : aujourd\'hui ' . $aujourdhui . ', demain ' . $demain);
