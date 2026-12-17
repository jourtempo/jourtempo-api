<?php
// Exécute jeedom/scenario-code.php hors de Jeedom, avec une source locale et une heure imposées.
// php tests/jeedom.php <fichier tempo.json ou "panne"> <heure ISO> [fichier mémoire du scénario]
class FausseCommande {
  public static $valeurs = array();
  private $nom;
  public function __construct($nom) { $this->nom = $nom; }
  public function event($valeur) { self::$valeurs[$this->nom] = $valeur; }
}
class cmd {
  public static function byString($nom) { return new FausseCommande(preg_replace('/^#\[Maison\]\[Tempo\]\[(.*)\]#$/', '$1', $nom)); }
}
class FauxScenario {
  private $fichier;
  public function __construct($fichier) { $this->fichier = $fichier; }
  public function setLog($texte) { fwrite(STDERR, $texte . "\n"); }
  public function setData($cle, $valeur) { if ($this->fichier) file_put_contents($this->fichier, $valeur); }
  public function getData($cle) { return ($this->fichier && is_file($this->fichier)) ? file_get_contents($this->fichier) : ''; }
}
define('JOURTEMPO_ESSAI_SOURCE', $argv[1] === 'panne' ? __DIR__ . '/absent.json' : $argv[1]);
define('JOURTEMPO_ESSAI_HEURE', $argv[2]);
$scenario = new FauxScenario(isset($argv[3]) ? $argv[3] : null);
eval(file_get_contents(__DIR__ . '/../jeedom/scenario-code.php'));
echo json_encode(FausseCommande::$valeurs), "\n";
