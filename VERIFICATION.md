# Rapport de vérification — 2026-12-02

## Vérifications effectuées dans cet environnement
- `python -m compileall -q .` : réussi.
- `python -m pytest -q --disable-warnings` : 24 tests réussis.
- Les trois fichiers CatBoost se chargent avec 49 variables chacun (WIN 100 arbres, TOP3 281, TOP5 156).
- Le parseur texte MDJS ne convertit plus des nombres isolés en cotes.
- Le synchroniseur MDJS échoue de manière sûre et écrit `mdjs_unavailable` sans données inventées.
- Les caches football historiques douteux ont été retirés de cette livraison.

## Non vérifié
- Démarrage Streamlit non testé ici : Streamlit n'est pas installé dans l'environnement de construction. `run_app.bat` installe les dépendances sur le PC Windows.
- Accès réseau direct à MDJS non vérifié : la résolution DNS du domaine a échoué depuis l'environnement de construction.
- Accès réseau direct à PMU non vérifié dans ce test.
- Les métriques prédictives CatBoost et les performances futures ne sont pas garanties. Le modèle reste conditionné à la couverture live des variables et à une validation historique adéquate.
