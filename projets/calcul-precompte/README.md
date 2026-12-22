# Calculateur du virement net après prélèvement des cotisations (2027)

Page autonome (`index.html`), testée par `node projets/calcul-precompte/test.js`.
Test : 200 visiteurs et 5 demandes au plus tard le 12 janvier 2027. Sinon, arrêt ou un seul pivot.

## Calcul
Virement = ventes − commission − ventes × (cotisations + formation + taxe de chambre + impôt si versement libératoire).
La base est le prix payé par le client, commission comprise. Chaque montant est arrondi au centime.

## Ce qui est vérifié, au 22 décembre 2026
| Point | Source | Niveau |
|---|---|---|
| Généralisation au 1er janvier 2027, plateforme qui prélève au taux communiqué par l'Urssaf | [Bpifrance Création](https://bpifrance-creation.fr/entrepreneur/actualites/micro-entrepreneurs-cotisations-sociales-prelevement-a-source-2027), qui reprend service-public | Organisme public |
| Taux 12,3 / 21,2 / 25,6 / 23,2 % et versement libératoire 1 / 1,7 / 2,2 % | [service-public](https://www.service-public.gouv.fr/entreprendre/vosdroits/F36232) | Officiel, pour 2026 |
| Mêmes taux en 2027 | [LégiSocial](https://www.legisocial.fr/reperes-sociaux/cotisations-sociales-auto-entrepreneurs-2027.html) | Non officiel |
| Formation 0,1 / 0,2 / 0,3 % | [justice.fr](https://www.justice.fr/fiche/contribution-formation-professionnelle-cfp-entrepreneurs-individuels-compris-micro-entrepreneurs) | Officiel |
| Taxes de chambre | [justice.fr](https://www.justice.fr/fiche/taxes-frais-chambre-consulaire-micro-entrepreneur) | Officiel, page de décembre 2025 |
| Acre : exonération de 25 % au lieu de 50 % depuis le 1er juillet 2026 | [service-public](https://entreprendre.service-public.gouv.fr/actualites/A18795?lang=fr) | Officiel |
| Taux avec Acre par activité | [La Micro by Flo](https://lamicrobyflo.fr/changements-acre-2026/) | Non officiel |
| Report à 2028 pour les plateformes hors L. 7342-1, voté par le Sénat | [amendement 615](https://www.senat.fr/amendements/2026-2027/138/Amdt_615.html) | Officiel |
| Report absent du texte définitif : article 14 ter supprimé | [texte n° 412](https://www.assemblee-nationale.fr/dyn/17/textes/l17t0412_texte-adopte-provisoire.pdf) et [dossier du Sénat](https://www.senat.fr/dossier-legislatif/plfss2027.html) | Officiel, version provisoire |

## Ce qui reste incertain
- Décret n° 2026-1213 du 18 décembre 2026 et fiches pratiques de l'Urssaf : lus seulement à travers des articles.
  Légifrance et l'Urssaf refusent la lecture automatique, même une fois autorisés dans l'environnement.
  C'est le cas de la base avant commission, du contenu du taux, de l'arrondi, du critère d'encaissement par la plateforme,
  des plateformes volontaires et du délai des nouveaux inscrits.
  Sources : [Micropedia](https://www.micropedia.fr/actualites/prelevement-cotisations-plateformes),
  [Abby](https://abby.fr/guide/micro-entreprise/prelevement-cotisations-urssaf-plateformes),
  [Extencia](https://www.extencia.fr/prelevement-a-la-source-cotisations-plateformes).
- Formation des services commerciaux : 0,1 % selon justice.fr, 0,2 % selon LégiSocial. La page retient 0,1 %.
- Formation : justice.fr la dit payée une fois par an en novembre, d'autres sources la disent incluse dans chaque prélèvement. La page l'inclut.
- Vente de biens (Etsy, Vinted, etc.) : aucune liste officielle trouvée. Le Conseil constitutionnel, saisi le 21 décembre, n'a pas encore rendu sa décision sur la loi.

## Concurrence
[mesindependants.fr](https://www.mesindependants.fr/precompte-cotisations-plateformes-micro-entrepreneur) propose déjà un simulateur gratuit
sur ce sujet (commission, Acre, versement libératoire, ventes hors plateforme). L'idée d'un sujet sans outil dédié est donc fausse.
Ce que cette page ajoute : taxe de chambre et taux annoncé par la plateforme. Cela ne suffit pas à amener des visiteurs.

## Mise en ligne
Hébergement : GitHub Pages, gratuit pour ce dépôt public ([limites](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)).
Convient à ce test, pas à un service payant : il faudrait alors changer d'hébergeur.
Mesure : `projets/mesure.js`, sans compte ni cookie, avec le service gratuit [Abacus](https://v2.jasoncameron.dev/abacus).
À lire avec WebFetch (404 = zéro) :
- visites : https://abacus.jasoncameron.dev/get/5aday-relais/calcul-precompte-visite
- premières saisies, le meilleur signe humain : https://abacus.jasoncameron.dev/get/5aday-relais/calcul-precompte-usage
- clics « je paierais 3 € » : https://abacus.jasoncameron.dev/get/5aday-relais/calcul-precompte-interet
- visites sans les robots connus : https://10aday.goatcounter.com/counter/%2F5aday%2Fprojets%2Fcalcul-precompte%2F.json (avec curl)

Une personne qui recharge la page compte deux fois, et n'importe qui peut gonfler les compteurs.
Adresse : https://lawatch.github.io/5aday/projets/calcul-precompte/
