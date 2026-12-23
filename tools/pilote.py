#!/usr/bin/env python3
"""Tableau de bord, choix du rôle, contrôle et relais git entre les passages.

  pilote.py            tableau de bord et rôle
  pilote.py debut      reprend le dernier état du relais, puis affiche le tableau de bord
  pilote.py controle   vérifie la cohérence des fichiers
  pilote.py fin "msg"  contrôle, enregistre, pousse sur la branche courante puis sur la branche principale
"""
import csv
import datetime as dt
import io
import json
import pathlib
import subprocess
import sys
import time

RACINE = pathlib.Path(__file__).resolve().parent.parent
NOTES = ("potentiel", "probabilite", "autonomie", "effort")
STATUTS = {"idee", "construction", "publication", "gagnante", "arretee"}
ACTIFS = {"construction", "publication"}
FICHE = ("hypothese", "mesure", "seuil", "critere_arret", "canal", "encaissement", "debut", "echeance")
COMPTES = {"aucun", "commun"}  # "commun" : le compte d'encaissement unique, partagé par tous les tests
FORMAT = "%Y-%m-%dT%H:%MZ"


def lire_csv(texte):
    return list(csv.DictReader(io.StringIO(texte)))


def sans_doublon(passages):
    """Des agents parallèles s'enregistrent dans le désordre, ou complètent le coût d'une même ligne chacun de son côté."""
    uniques = {}
    for p in passages:
        cle = p["date_utc"], p["session"]
        if cle not in uniques or p["cout_eq_usd"]:
            uniques[cle] = p
    return sorted(uniques.values(), key=lambda p: p["date_utc"])


def charger(racine=RACINE):
    s = racine / "state"
    return (json.loads((s / "config.json").read_text("utf-8")),
            [json.loads(f.read_text("utf-8")) for f in sorted((s / "experiences").glob("*.json"))],
            lire_csv((s / "registre.csv").read_text("utf-8")),
            sans_doublon(lire_csv((s / "passages.csv").read_text("utf-8"))))


def score(e):
    return e["potentiel"] * e["probabilite"] * e["autonomie"] / e["effort"]


def horodatage(p):
    return dt.datetime.strptime(p["date_utc"], FORMAT).replace(tzinfo=dt.timezone.utc)


def conso(passages, maintenant, jours=7):
    """Coût mesuré sur les derniers jours. Un passage sans mesure compte pour la moyenne des autres."""
    recents = [p for p in passages if maintenant - horodatage(p) < dt.timedelta(days=jours)]
    mesures = [float(p["cout_eq_usd"]) for p in passages if p["cout_eq_usd"]]
    moyenne = sum(mesures) / len(mesures) if mesures else 0
    return sum(float(p["cout_eq_usd"]) if p["cout_eq_usd"] else moyenne for p in recents)


def controler(cfg, exps, registre, passages):
    err, ids = [], [e.get("id") for e in exps]
    if len(ids) != len(set(ids)):
        err.append("identifiants en double")
    for e in exps:
        i = e.get("id")
        if e.get("statut") not in STATUTS:
            err.append(f"{i} : statut invalide")
        if any(e.get(n) not in (1, 2, 3, 4, 5) for n in NOTES):
            err.append(f"{i} : notes de 1 à 5 requises")
        if e.get("statut") in ACTIFS:
            manque = [k for k in FICHE if not e.get(k)]
            if manque:
                err.append(f"{i} : manque {', '.join(manque)}")
            elif e.get("compte") not in COMPTES:
                err.append(f"{i} : compte doit valoir aucun ou commun, jamais un compte par site")
            else:
                duree = dt.date.fromisoformat(e["echeance"]) - dt.date.fromisoformat(e["debut"])
                if not 0 < duree.days <= cfg["duree_max_jours"]:
                    err.append(f"{i} : durée invalide")
    familles = [e.get("famille") for e in exps if e.get("statut") in ACTIFS]
    for f in sorted({str(f) for f in familles if not f or familles.count(f) > 2}):
        err.append(f"famille {f} : à renseigner, et deux tests actifs au maximum par famille")
    if sum(e.get("statut") in ACTIFS for e in exps) > cfg["max_actifs"]:
        err.append("trop de tests actifs")
    for r in registre:
        if r["experience"] not in ids or not r["preuve"]:
            err.append(f"registre {r['date']} : test inconnu ou preuve absente")
        try:
            float(r["montant_eur"])
        except ValueError:
            err.append(f"registre {r['date']} : montant invalide")
    if registre and not cfg["statut_legal_ok"]:
        err.append("encaissement alors que statut_legal_ok est faux")
    for n, p in enumerate(passages, 1):
        try:
            horodatage(p)
            float(p["cout_eq_usd"] or 0)
            int(p["numero"])
        except ValueError:
            err.append(f"passage {n} : date, numéro ou coût invalide")
    return err


def choisir_role(cfg, exps, passages, maintenant, dernier_bilan=None):
    jour = maintenant.date()
    if passages:
        ecart = maintenant - horodatage(passages[-1])
        if ecart < dt.timedelta(hours=cfg["ecart_min_heures"]):
            return "repos", "un passage a eu lieu il y a moins de %s h" % cfg["ecart_min_heures"]
    if conso(passages, maintenant) >= cfg["plafond_7j_eq_usd"]:
        return "repos", "plafond de consommation atteint sur 7 jours"
    # Lissage : au plus une part du plafond par 24 h, pour ne pas vider la semaine d'un coup.
    if conso(passages, maintenant, 1) >= cfg["plafond_7j_eq_usd"] * cfg["part_24h"]:
        return "repos", "budget des dernières 24 h utilisé"
    actifs = [e for e in exps if e["statut"] in ACTIFS]
    echus = [e for e in actifs if dt.date.fromisoformat(e["echeance"]) <= jour]
    if echus:
        return "arbitrer", echus[0]["id"]
    premier = horodatage(passages[0]).date() if passages else jour
    if (jour - (dernier_bilan or premier)).days >= 7:
        return "bilan", "bilan de la semaine"
    idees = sorted((e for e in exps if e["statut"] == "idee" and not e.get("bloque_par")), key=score, reverse=True)
    # Le test libre le moins récemment travaillé passe en premier, une fois par jour au plus.
    # "attendre" : aucun passage à y consacrer avant l'échéance.
    libres = sorted((e for e in actifs if not e.get("bloque_par") and not e.get("attendre")
                     and e.get("dernier_passage", "") < jour.isoformat()),
                    key=lambda e: e.get("dernier_passage", ""))
    explorer = None
    if len(idees) < cfg["idees_min"]:
        explorer = "explorer", "ajouter au moins 3 idées de familles nouvelles, puis construire la meilleure"
    elif len(actifs) < cfg["max_actifs"]:
        explorer = "explorer", f"{idees[0]['id']} : prouver la demande et le canal, puis construire ou arrêter"
    # Alternance : un passage sur deux ouvre de nouvelles pistes, l'autre fait avancer les tests en cours.
    vient_d_explorer = bool(passages) and passages[-1].get("role") == "explorer"
    if libres and (vient_d_explorer or not explorer):
        e = libres[0]
        return ("construire" if e["statut"] == "construction" else "publier"), e["id"]
    return explorer or ("repos", "tous les tests ont déjà avancé aujourd'hui ou attendent")


def git(*args, ok=True):
    r = subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True)
    if ok and r.returncode:
        sys.exit(f"git {' '.join(args)} : {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip() if r.returncode == 0 else None


def nombre_passages(ref):
    texte = git("show", f"{ref}:state/passages.csv", ok=False)
    return len(lire_csv(texte)) if texte else 0


def principale():
    return charger()[0]["branche_principale"]


def fusionner_principale():
    ref = "refs/remotes/origin/" + principale()
    if git("rev-parse", "--verify", "--quiet", ref, ok=False):
        git("merge", "--quiet", "--no-edit", ref)


def reprendre():
    if git("status", "--porcelain"):
        sys.exit("Des fichiers sont modifiés : les enregistrer avant de reprendre le relais.")
    git("fetch", "--quiet", "origin", "+refs/heads/*:refs/remotes/origin/*")
    refs = git("for-each-ref", "--sort=-committerdate", "--format=%(refname)",
               "refs/remotes/origin/main", "refs/remotes/origin/claude").splitlines()
    if not refs:
        return
    fusionner_principale()
    source = max(refs, key=nombre_passages)
    if nombre_passages(source) > nombre_passages("HEAD"):
        git("merge", "--quiet", "--no-edit", source)
        print("Relais repris depuis", source.removeprefix("refs/remotes/origin/"))


def tableau():
    cfg, exps, registre, passages = charger()
    err = controler(cfg, exps, registre, passages)
    if err:
        sys.exit("ERREURS\n- " + "\n- ".join(err))
    maintenant = dt.datetime.now(dt.timezone.utc)
    bilans = sorted(p.stem for p in (RACINE / "bilans").glob("20*.md"))
    print(f"Encaissé : {sum(float(r['montant_eur']) for r in registre):.2f} EUR")
    print(f"Consommation sur 7 jours : {conso(passages, maintenant):.2f} / {cfg['plafond_7j_eq_usd']} (équivalent $)")
    for e in sorted(exps, key=score, reverse=True):
        print(f"{score(e):5.1f}  {e['statut']:<12} {e['id']}  [{e.get('famille', '?')}]  {e.get('echeance', '')}")
    print("Rôle du passage : %s -> %s" % choisir_role(
        cfg, exps, passages, maintenant, dt.date.fromisoformat(bilans[-1]) if bilans else None))


def verifier_fusion():
    err = controler(*charger())
    if err:
        sys.exit("ERREURS après fusion, branche principale inchangée\n- " + "\n- ".join(err))


def finir(message):
    err = controler(*charger())
    if err:
        sys.exit("ERREURS\n- " + "\n- ".join(err))
    branche = git("symbolic-ref", "--short", "HEAD")
    git("add", "-A")
    if git("status", "--porcelain"):
        git("commit", "--quiet", "-m", message)
    git("push", "--quiet", "-u", "origin", branche)
    print("Poussé sur", branche)
    if branche == principale():
        return
    # Un autre agent peut publier au même moment : reprendre sa version et réessayer.
    for essai in range(4):
        git("fetch", "--quiet", "origin", "+refs/heads/*:refs/remotes/origin/*")
        fusionner_principale()
        verifier_fusion()
        if git("push", "--quiet", "origin", branche, f"{branche}:{principale()}", ok=False) is not None:
            print("Publié sur", principale())
            return
        time.sleep(2 ** essai)
    sys.exit("Branche principale occupée : le travail est gardé sur " + branche)


def main(args):
    commande = args[0] if args else "tableau"
    if commande == "debut":
        reprendre()
        # Le relais a pu mettre ce script à jour : relancer la version reprise.
        return subprocess.run([sys.executable, __file__, "tableau"]).returncode
    if commande == "tableau":
        tableau()
    elif commande == "controle":
        err = controler(*charger())
        print("ERREURS\n- " + "\n- ".join(err) if err else "OK")
        return bool(err)
    elif commande == "fin" and len(args) == 2:
        finir(args[1])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
