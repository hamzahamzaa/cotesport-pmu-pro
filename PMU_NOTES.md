# Intégration PMU — version API gratuite

## Modifications incluses
- Remplacement de l'ancien écran de saisie uniquement manuelle par un flux : date → programme → course → partants/cotes → classement → combinaisons.
- `courses_api.py` interroge l'interface JSON publique PMU sans clé API et tente plusieurs identifiants de client pour mieux tolérer les changements d'URL.
- Extraction des numéros, noms, musique, cotes publiées, jockeys, entraîneurs et champs de handicap/corde lorsqu'ils sont présents.
- `pmu_engine.py` parse la musique, y compris les années entre parenthèses, calcule un score indicatif à partir des cotes disponibles et de la forme récente, puis produit des combinaisons distinctes.
- Conservation d'une saisie manuelle de secours si l'API est indisponible.
- Aucun tirage aléatoire et aucune cote fictive ne sont générés.

## Limites
- L'interface PMU utilisée est publique mais non officiellement documentée ; elle peut changer, limiter ou interrompre l'accès.
- Certaines courses n'ont pas encore de cotes publiées ; dans ce cas le classement s'appuie sur la musique seule et l'indique.
- Le score est heuristique, non calibré comme probabilité de victoire. Les combinaisons ne garantissent aucun gain.
- Vérifier les partants, non-partants et cotes sur PMU juste avant la course.

## Tests locaux
```powershell
python -m unittest -v
```


## Améliorations du moteur — 2026-12-05
- Ajout de Top4% par simulation sans remise et cohérence Top3 ≤ Top4 ≤ Top5.
- Le générateur utilise le signal Top3, Top4 ou Top5 selon le nombre de chevaux demandé (3, 4 ou 5).
- Ajout d'accélération de forme, pénalité de régression bornée et meilleure performance récente.
- Évaluation enrichie avec rappel et précision Top3/Top4/Top5.
- Voir `PMU_ENGINE_IMPROVEMENT_2026-12-05.md` pour les limites et la validation.
