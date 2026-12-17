# Jeedom : couleur Tempo dans un virtuel

1. Plugin **Virtuel** : créez un équipement `Tempo` dans l'objet `Maison`, avec deux commandes **info** de sous-type
   *autre* : `Aujourdhui` et `Demain`.
2. Créez un scénario en mode **programmé**, cron `0 6,12 * * *` et `10 11,12,13,18 * * *` (6 h pile pour le changement
   de jour Tempo, midi pour l'échéance des données en cas de panne, puis 11 h 10, 12 h 10, 13 h 10 et 18 h 10 pour la
   couleur du lendemain : jamais deux relevés à moins de 10 minutes). Jeedom doit être réglé à l'heure de Paris (Réglages > Système > Configuration > Date/heure).
3. Ajoutez un bloc **Code** et collez le contenu de [`scenario-code.php`](scenario-code.php).
4. Adaptez `#[Maison][Tempo][…]#` si votre objet ou votre équipement porte un autre nom.

Les commandes valent `bleu`, `blanc`, `rouge`, ou `inconnu` : demain avant l'annonce de RTE (vers 10 h 30), ou les deux
quand jourtempo.fr ne répond pas et que la dernière réponse gardée par le scénario est périmée. Le jour Tempo va de 6 h à 6 h : « Aujourdhui »
change à 6 h, pas à minuit. Un scénario de délestage doit prévoir le cas `inconnu`.
Elles peuvent déclencher vos autres scénarios (`#[Maison][Tempo][Demain]# == "rouge"` → notification, délestage…).

Données : RTE, via [Jour Tempo](https://jourtempo.fr/api/).
