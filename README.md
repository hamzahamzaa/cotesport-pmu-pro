# CoteSport & Courses Pro

Application Streamlit FR/AR pour le suivi de tickets et l'analyse indicative PMU/Quinté+.

## Installation Windows

1. Installer Python 3.11 et cocher **Add Python to PATH**.
2. Extraire tous les fichiers de ce ZIP dans un dossier, par exemple `C:\CoteSport_Pro`. Le fichier `app.py` doit être directement dans ce dossier.
3. Double-cliquer sur `run_app.bat`, ou exécuter depuis PowerShell :

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m streamlit run app.py
```

L'application s'ouvre normalement sur `http://localhost:8501`.

## Football / MDJS

Le générateur Football n'accepte que des données marquées comme flux MDJS vérifié. Les anciens caches douteux ont été retirés et le parseur texte qui pouvait répéter une même cote sur plusieurs marchés a été neutralisé. La page MDJS est accessible publiquement, mais son flux structuré de marchés/cotes n'a pas encore été capturé et validé dans cette version. La synchronisation affiche donc un statut indisponible et ne fabrique aucune cote. Le générateur restera bloqué tant qu'un flux officiel exploitable n'est pas validé.

## PMU / Quinté+

1. Ouvrir l'onglet **Courses (Quinté+)**.
2. Choisir la date et cliquer sur **Charger le programme PMU**.
3. Sélectionner la course et charger les partants.
4. Lancer l'analyse puis générer les combinaisons Tiercé, Quarté ou Quinté+.

L'API publique PMU n'est pas officiellement documentée et peut être temporairement indisponible. Le classement repose sur la musique, les cotes réellement reçues et des règles quantitatives. Win%, Top3% et Top5% sont des estimations de simulation non calibrées historiquement. Les tickets diversifient les chevaux mais ne garantissent pas l'arrivée.

Les modèles CatBoost WIN/TOP3/TOP5 sont fournis avec leur manifeste de 49 variables. Ils ne sont utilisés que si les données du flux couvrent au moins 30% des variables requises. Si la couverture est insuffisante, l'application revient explicitement au moteur heuristique. La présence des fichiers modèles ne prouve pas à elle seule leur performance sur les courses futures.

## Tests

Dans le dossier du projet :

```powershell
python -m compileall -q .
python -m pytest -q
```

Les tests locaux vérifient les moteurs, les filtres non-partants, la cohérence des combinaisons, le schéma CatBoost et le refus des cotes MDJS non vérifiées. Ils ne remplacent pas un test réseau en direct auprès de MDJS ou PMU.

## Responsabilité

Le programme ne place aucun pari, ne réserve aucun ticket et ne garantit aucun gain. Réservé aux personnes majeures. Ne misez jamais de l'argent que vous ne pouvez pas vous permettre de perdre.


### Enrichissement avancé CatBoost (facultatif)

- Le flux PMU public reste la source principale et continue de fonctionner sans clé.
- CatBoost exige désormais au moins **70 % de couverture réelle** des cellules de variables avant activation. Une couverture de 32 % ne déclenche donc plus le modèle.
- Pour enrichir les partants avec des indicateurs ELO, forme et statistiques détaillées, le projet prend en charge l'API Turf.bzh sous licence. Il faut une licence API et un abonnement actif auprès de ce fournisseur.
- Copier `.env.example` vers `.env`, puis renseigner `TURFBZH_API_KEY`. Sans clé, l'application affiche clairement que l'enrichissement externe n'est pas configuré et reste sur PMU.
- `PMU_CATBOOST_MIN_COVERAGE=0.70` permet de régler le seuil (minimum accepté 50 %, maximum 95 %).
- Les valeurs Turf.bzh ne remplacent jamais les valeurs déjà reçues de PMU ; elles ne remplissent que les champs absents. Aucun champ absent n'est inventé.

La couverture des variables mesure la disponibilité des entrées, pas la précision des prédictions. Même avec 100 % de champs remplis, cela ne garantit pas 100 % de réussite.

## PMU CatBoost compact (13 variables)

Le moteur inclut maintenant un modèle PMU compact indépendant du modèle externe à 49 variables. Il utilise 13 indicateurs que le moteur calcule à partir des partants (forme, Top3/Top5 récents, régularité, fautes, marché, gains/numéro, ferrure, driver, âge et taille du peloton).

Le jeu historique actuellement inclus ne contient que 8 dates de courses. Pour éviter un entraînement fragile, `train_pmu_compact.py` refuse de créer des modèles avant 30 courses distinctes et effectue une validation chronologique. Après accumulation de résultats confirmés, lancer `train_pmu_compact.bat` ou `python train_pmu_compact.py`.

Les variables live du modèle compact sont séparées des variables ELO/Turf.bzh absentes : 13/13 signifie que les 13 entrées du schéma compact sont calculables, pas que le modèle est déjà entraîné ni que ses prédictions sont exactes. Le modèle étendu à 49 variables reste optionnel.
