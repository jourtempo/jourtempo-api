<?php
// Exécute jeedom/scenario-code.php hors de Jeedom, avec une source locale et une heure imposée.
// php tests/jeedom.php <fichier tempo.json> <heure ISO>
class FausseCommande {
  public static $valeurs = array();
  private $nom;
  public function __construct($nom) { $this->nom = $nom; }
  public function event($valeur) { self::$valeurs[$this->nom] = $valeur; }
}
class cmd {
  public static function byString($nom) { return new FausseCommande(preg_replace('/^#\[Maison\]\[Tempo\]\[(.*)\]#$/', '$1', $nom)); }
}
class FauxScenario { public function setLog($texte) { fwrite(STDERR, $texte . "\n"); } }

$scenario = new FauxScenario();
$source = $argv[1];
$maintenant = new DateTimeImmutable($argv[2]);
(function () use ($scenario, $source, $maintenant) {
  eval(file_get_contents(__DIR__ . '/../jeedom/scenario-code.php'));
})();
echo json_encode(FausseCommande::$valeurs), "\n";
