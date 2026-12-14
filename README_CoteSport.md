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
