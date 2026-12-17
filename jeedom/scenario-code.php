// Bloc « Code » d'un scénario Jeedom : couleur Tempo facturée (API gratuite Jour Tempo, données RTE).
// Doc : https://jourtempo.fr/api/ — voir README.md pour le virtuel et la programmation.
// Le jour Tempo va de 6 h à 6 h (heure de Paris) : entre minuit et 6 h, on facture encore la couleur de la veille.
// L'API change de date peu après minuit : on cherche donc la date du jour facturé dans « calendrier ».
// La dernière réponse valable est gardée dans le scénario : une panne n'efface rien tant qu'elle est valable, et
// au-delà de perime_apres les deux commandes passent à « inconnu ».
(function ($scenario) {
  $paris = new DateTimeZone('Europe/Paris');
  $maintenant = defined('JOURTEMPO_ESSAI_HEURE') ? new DateTimeImmutable(JOURTEMPO_ESSAI_HEURE) : new DateTimeImmutable('now');
  $source = defined('JOURTEMPO_ESSAI_SOURCE') ? JOURTEMPO_ESSAI_SOURCE : 'https://jourtempo.fr/api/v1/tempo.json';
  $aujourdhuiCmd = cmd::byString('#[Maison][Tempo][Aujourdhui]#');
  $demainCmd = cmd::byString('#[Maison][Tempo][Demain]#');
  if (!is_object($aujourdhuiCmd) || !is_object($demainCmd)) {
    $scenario->setLog('Jour Tempo : commandes #[Maison][Tempo][Aujourdhui]# et #[Maison][Tempo][Demain]# introuvables');
    return;
  }
  // Heure affichée à Paris, moins 6 h : la date du jour Tempo facturé (juste aussi les nuits de changement d'heure).
  $jour = new DateTimeImmutable($maintenant->setTimezone($paris)->format('Y-m-d H:i:s'), new DateTimeZone('UTC'));
  $jour = $jour->modify('-6 hours');
  $couleur = function ($tempo, $date) {
    $code = isset($tempo['calendrier'][$date]) ? $tempo['calendrier'][$date] : null;
    return in_array($code, array('bleu', 'blanc', 'rouge'), true) ? $code : 'inconnu';
  };
  // Réponse utilisable : date de validité complète et réelle (pas de 30 février ni de 11:59:99), pas encore passée,
  // et un calendrier qui contient la couleur du jour facturé.
  $utilisable = function ($tempo) use ($maintenant, $jour, $couleur) {
    if (!is_array($tempo) || !isset($tempo['calendrier']) || !is_array($tempo['calendrier'])
        || !isset($tempo['perime_apres']) || !is_string($tempo['perime_apres'])
        || !preg_match('/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$/', $tempo['perime_apres'])) {
      return false;
    }
    $limite = DateTimeImmutable::createFromFormat(DATE_ATOM, $tempo['perime_apres']);
    if ($limite === false || $limite->format(DATE_ATOM) !== $tempo['perime_apres']) {
      return false;
    }
    return $maintenant < $limite && $couleur($tempo, $jour->format('Y-m-d')) !== 'inconnu';
  };
  $contexte = stream_context_create(array('http' => array('timeout' => 10, 'header' => "User-Agent: jeedom-scenario-tempo/1.0\r\n")));
  $json = @file_get_contents($source, false, $contexte);
  $tempo = $json ? json_decode($json, true) : null;
  $garde = json_decode((string) $scenario->getData('jourtempo'), true);
  $collecte = function ($t) {
    return (is_array($t) && isset($t['collecte_le']) && is_string($t['collecte_le'])) ? strtotime($t['collecte_le']) : false;
  };
  // Une réponse plus ancienne que celle gardée (encore valable) ne la remplace pas.
  $plusAncienne = $utilisable($garde) && $collecte($tempo) !== false && $collecte($garde) !== false
    && $collecte($tempo) < $collecte($garde);
  if ($utilisable($tempo) && !$plusAncienne) {
    $scenario->setData('jourtempo', $json);  // mémoire pour la prochaine exécution
  } else {
    $tempo = $garde;  // panne ou réponse inutilisable : dernière réponse gardée
    if (!$utilisable($tempo)) {
      $aujourdhuiCmd->event('inconnu');
      $demainCmd->event('inconnu');
      $scenario->setLog('Jour Tempo : pas de donnée valable, couleurs inconnues');
      return;
    }
  }
  $aujourdhui = $couleur($tempo, $jour->format('Y-m-d'));
  $demain = $couleur($tempo, $jour->modify('+1 day')->format('Y-m-d'));
  $aujourdhuiCmd->event($aujourdhui);
  $demainCmd->event($demain);
  $scenario->setLog('Jour Tempo : aujourd\'hui ' . $aujourdhui . ', demain ' . $demain);
})($scenario);
