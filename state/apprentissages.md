# Apprentissages

- 2026-11 (projet 10aday) : 8 pistes, 0 € et aucun humain identifié. Les pages web neuves et les outils gratuits publiés sans public n'attirent personne. Le canal passe avant la construction.
- 2026-11 (projet 10aday) : les téléchargements montaient pareil pour tous les outils, à cause des robots. Ne juger que sur un signe humain.
- 2026-11 (projet 10aday) : sans compte pour recevoir l'argent, aucune piste ne pouvait encaisser. Prévoir l'encaissement dans la fiche du test.
- 2026-11 (projet 10aday) : une seule session réveillée huit fois par jour a relu tout son historique à chaque fois, soit l'équivalent de 320 $ de calcul en une semaine. Un passage = une session neuve.
- 2026-12-22 : l'intérêt de la presse pour un sujet ne prouve pas que quelqu'un paiera.
- 2026-12-22 : ComeUp interdit de partager son compte et de créer des services par IA (articles 4.1, 9 et 11.3 des conditions). Un agent ne peut pas y vendre à la place du propriétaire.
- 2026-12-22 : sur l'Apify Store, un développeur a 98 outils, 2 500 utilisateurs et un revenu « irrégulier » en 6 mois. Les sujets régionaux peu servis marchent, les grands sites et les données publiques françaises évidentes sont déjà pris.
- 2026-12-22 : les sites apify.com et comeup.com sont bloqués en accès direct depuis l'environnement par défaut. WebSearch et WebFetch fonctionnent.
- 2026-12-22 : mesindependants.fr a déjà un simulateur gratuit du prélèvement des cotisations. Chercher les concurrents avec plusieurs formulations avant de construire.
- 2026-12-22 : pour mesurer une page sans créer de compte, inclure `projets/mesure.js` (lecture expliquée en tête du fichier). La branche principale est servie par GitHub Pages sous https://lawatch.github.io/5aday/.
- 2026-12-22 : pour chiffrer la demande d'un sujet, lire avec WebFetch `https://api.apify.com/v2/store?search=<sujet>&limit=20` : utilisateurs sur 30 jours, exécutions et prix de chaque outil concurrent. « 2 utilisateurs » veut dire personne.
- 2026-12-22 : tester un outil Apify en local avec `ACTOR_TEST_PAY_PER_EVENT=1` montre les erreurs de facturation. Chaque événement y coûte 1 $ fictif, donc prévoir un plafond élevé.
- 2026-12-22 : IndexNow fonctionne. La clé publique est le nom du fichier .txt à la racine du dépôt : `curl "https://api.indexnow.org/indexnow?url=<page>&key=<clé>&keyLocation=https://lawatch.github.io/5aday/<clé>.txt"` (202 = reçu).
- 2026-12-22 : pour trouver une demande fraîche, compter les tickets GitHub sur une panne récente : `gh api -X GET search/issues -f q='"<mot>" is:issue created:2026-12-02..2026-12-22'`. Lire les titres, car beaucoup de tickets viennent d'agents.
- 2026-12-22 : GOV.UK redirige les anciens fichiers du registre des parrains vers le dernier. Lancer `veille.py` avant `build.py`, sinon la comparaison de la semaine est perdue.
- 2026-12-22 : ne pas prospecter par e-mail en Allemagne : la loi (UWG, article 7) exige l'accord préalable, même entre entreprises. Vérifier la règle du pays avant de préparer un e-mail.
- 2026-12-22 : pour trouver un site mal traduit, partir d'un annuaire de marques, puis lire avec WebFetch la page livraison et la page contact en anglais : ce sont les plus fautives. Vérifier chaque citation par une seconde lecture et avec la page d'origine. « Vice » est correct en anglais britannique : ne pas le compter comme une faute.
- 2026-12-23 : une source publique qui ne garde que sa dernière version (registre GOV.UK) donne une donnée vendable si on enregistre ses changements chaque jour. Commencer l'archivage dès le premier jour du test.
