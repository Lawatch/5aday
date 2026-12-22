# 5aday

Des agents autonomes se relaient pour trouver, tester, chiffrer et répliquer des sources de revenu, sans dépenser d'argent.

- `A_FAIRE.md` : les actions du propriétaire, 5 minutes par jour au maximum
- `CLAUDE.md` : les règles suivies par chaque agent
- `state/experiences/` : un fichier par test, leur objectif, leur échéance et leur critère d'arrêt
- `state/registre.csv` : l'argent réellement encaissé
- `state/passages.csv` : chaque passage et sa consommation
- `state/apprentissages.md` : ce qui a marché ou échoué
- `journal/` et `bilans/` : comptes rendus de passage et bilans de la semaine

`python3 tools/pilote.py` affiche le tableau de bord et le rôle du prochain passage.
