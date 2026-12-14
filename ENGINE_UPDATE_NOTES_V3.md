# CoteSport Pro — moteur PMU V3

## Changements
- Ajout d'un indicateur heuristique `Surprise/10` et d'un profil outsider. Il combine la forme récente, le poids relatif et une zone de cote intermédiaire; une cote très élevée seule n'est pas récompensée.
- Le générateur conserve le premier ticket basé sur le score principal. Pour les tickets suivants, il garde la couverture comme priorité et utilise `Surprise/10` comme critère secondaire, en plus de la qualité et de la limitation des répétitions.
- Libellé de couverture précisé: `partants valides classés`, car les non-partants sont exclus du classement.

## Limites
`Surprise/10` est un indicateur expérimental, pas une probabilité calibrée. Le poids relatif est seulement un proxy et ne remplace pas les statistiques historiques jockey/entraîneur, la discipline, l'état du terrain ou les performances sur l'hippodrome. Aucun gain n'est garanti.

## Vérifications
Tests unitaires et compilation Python à exécuter avec la commande indiquée dans le README. Une validation prédictive nécessite un backtest sur des courses passées avec données disponibles avant le départ, sans fuite des résultats.


## Correctif fiabilité — 07/12/2026

- Les données de risque de faute absentes sont désormais affichées comme « données insuffisantes », jamais comme 0 %.
- Lorsqu'une partie seulement des chevaux dispose de cette donnée, l'indicateur précise le nombre de chevaux renseignés.
- Cet indicateur est explicitement présenté comme non probabiliste.
- Vérification locale : 42 tests automatisés réussis et compilation Python réussie.

## Correctifs de cohérence — 07/12/2026 (révision ZIP)

- Le statut du modèle compact distingue désormais clairement le schéma de 13 variables, leur disponibilité réelle et l'absence de modèle compact entraîné. La mention ambiguë « 13/13 attendues » est supprimée.
- Le statut CatBoost 49 variables indique qu'il s'agit de modèles entraînés et chargés, avec le nombre d'observations documenté dans le manifeste. Une couverture live inférieure à 50% déclenche un avertissement visible.
- Le champ Win% affiché utilise maintenant la sortie WIN CatBoost blendée avec le score de règles, au lieu de n'afficher que la fréquence de simulation.
- L'indicateur de disqualification est renommé en indice heuristique d'incident récent dans la musique; il n'est plus présenté comme un taux de faute statistique.
- Le texte de complétude des données précise qu'il s'agit des six signaux suivis, pas d'une mesure exhaustive de la qualité.
- Les combinaisons sont explicitement décrites comme issues de scénarios simulés, sans prétendre constituer un backtest historique ni garantir le Top 5.
- `verify_clean.py` n'utilise plus un chemin Windows propre à une machine; il vérifie le fichier du projet ou un chemin fourni en argument.
- Vérifications locales: 41 tests unitaires passent; compilation Python réussie; les trois modèles CatBoost 49 variables sont chargés avec succès sur un test de 16 partants. Couverture de ce test synthétique: 16%, donc avertissement faible couverture attendu.
