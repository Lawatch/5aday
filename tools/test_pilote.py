import datetime as dt
import pathlib
import subprocess
import sys
import tempfile
import shutil
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pilote as p

T = dt.datetime(2026, 12, 23, 18, 0, tzinfo=dt.timezone.utc)
CFG = dict(statut_legal_ok=True, max_actifs=3, duree_max_jours=21, ecart_min_heures=3, plafond_7j_eq_usd=20,
           idees_min=3, part_24h=2 / 7)


def exp(i, statut="idee", **k):
    e = dict(id=i, statut=statut, potentiel=3, probabilite=3, autonomie=3, effort=3)
    if statut in p.ACTIFS:
        e.update({c: "x" for c in p.FICHE}, debut="2026-12-20", echeance="2027-01-05",
                 compte="aucun", famille=i)
    return {**e, **k}


def passage(n, heures, cout=""):
    return dict(numero=str(n), date_utc=(T - dt.timedelta(hours=heures)).strftime(p.FORMAT), cout_eq_usd=cout)


IDEES = [exp("a"), exp("b"), exp("c")]


class Role(unittest.TestCase):
    def role(self, exps, passages=(), bilan=None):
        return p.choisir_role(CFG, exps, list(passages), T, bilan)[0]

    def test_priorites(self):
        actif = exp("x", "publication")
        apres = [dict(passage(1, 5), role="explorer")]
        self.assertEqual(self.role(IDEES + [exp("x", "publication", echeance="2026-12-23")]), "arbitrer")
        self.assertEqual(self.role(IDEES + [actif], apres), "publier")
        self.assertEqual(self.role(IDEES + [exp("x", "construction")], apres), "construire")
        self.assertEqual(self.role(IDEES + [actif], [dict(passage(1, 5), role="publier")]), "explorer")
        self.assertEqual(self.role(IDEES[:2] + [actif]), "explorer")
        self.assertEqual(self.role(IDEES + [exp("x", "publication", bloque_par="fil")], apres), "explorer")
        attente = exp("x", "publication", attendre="canal faible")
        self.assertEqual(self.role(IDEES + [attente], apres), "explorer")
        self.assertEqual(self.role(IDEES + [{**attente, "echeance": "2026-12-23"}], apres), "arbitrer")

    def test_repos(self):
        self.assertEqual(self.role(IDEES, [passage(1, 1)]), "repos")
        self.assertEqual(self.role(IDEES, [passage(1, 30, "12"), passage(2, 10)]), "repos")
        self.assertEqual(self.role(IDEES, [passage(1, 10, "6")]), "repos")
        self.assertEqual(self.role(IDEES, [passage(1, 30, "6")]), "explorer")
        self.assertEqual(self.role(IDEES, [passage(1, 30, "2"), passage(2, 10)]), "explorer")
        plein = [exp(str(i), "publication", dernier_passage="2026-12-23") for i in range(3)]
        self.assertEqual(self.role(IDEES + plein), "repos")

    def test_bilan(self):
        vieux = [passage(1, 24 * 8)]
        self.assertEqual(self.role(IDEES, vieux), "bilan")
        self.assertEqual(self.role(IDEES, vieux, dt.date(2026, 12, 20)), "explorer")


class Controle(unittest.TestCase):
    def test_erreurs(self):
        ligne = dict(date="d", experience="a", montant_eur="5", preuve="p")
        self.assertEqual(p.controler(CFG, IDEES, [ligne], [passage(1, 5)]), [])
        self.assertTrue(p.controler(CFG, IDEES, [{**ligne, "preuve": ""}], []))
        self.assertTrue(p.controler({**CFG, "statut_legal_ok": False}, IDEES, [ligne], []))
        self.assertTrue(p.controler(CFG, [exp("x", "construction", canal="")], [], []))
        self.assertTrue(p.controler(CFG, [exp("x", "construction", echeance="2027-03-01")], [], []))
        self.assertTrue(p.controler(CFG, [exp(str(i), "construction") for i in range(4)], [], []))
        self.assertTrue(p.controler(CFG, [exp("x", "construction", compte="dedie")], [], []))
        self.assertTrue(p.controler(CFG, [exp(str(i), "construction", famille="web") for i in range(3)], [], []))
        self.assertEqual(p.controler(CFG, [exp(str(i), "construction") for i in range(3)], [], []), [])


class Doublons(unittest.TestCase):
    def test_garde_la_ligne_chiffree(self):
        a, b = (dict(passage(1, 5, c), session="s") for c in ("", "2"))
        autre = dict(passage(2, 9), session="t")
        self.assertEqual(p.sans_doublon([b, a, autre]), [autre, b])


class Relais(unittest.TestCase):
    def test_reprise_entre_branches(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)

            def g(ou, *a):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                               cwd=ou, check=True, capture_output=True)

            def lance(ou, *a):
                return subprocess.run([sys.executable, "tools/pilote.py", *a], cwd=ou, check=True,
                                      capture_output=True, text=True).stdout

            g(d, "init", "-q", "--bare", "-b", "main", "o.git")
            g(d, "clone", "-q", "o.git", "un")
            shutil.copytree(p.RACINE, d / "un", dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns(".git", "__pycache__"))
            un, deux = d / "un", d / "deux"
            cfg = un / "state/config.json"
            cfg.write_text(cfg.read_text().replace("claude/project-thread-asho8n", "main"))
            entete = "numero,date_utc,role,experience,session,cout_eq_usd,resume\n"
            csv1 = entete + "1,2026-12-01T08:00Z,explorer,,s,,r\n"
            (un / "state/passages.csv").write_text(csv1)
            g(un, "checkout", "-q", "-B", "main")
            for c in (("add", "-A"), ("commit", "-qm", "1"), ("push", "-q", "origin", "main")):
                g(un, *c)
            g(d, "clone", "-q", "o.git", "deux")
            g(deux, "checkout", "-q", "-b", "claude/deux")
            g(un, "checkout", "-q", "-b", "claude/un")
            (un / "state/passages.csv").write_text(csv1 + "2,2026-12-02T08:00Z,explorer,,s,,r\n")
            g(un, "config", "user.name", "t")
            g(un, "config", "user.email", "t@t")
            g(un, "config", "commit.gpgsign", "false")
            # Un autre fil publie entre-temps : son travail doit être conservé.
            (deux / "autre.txt").write_text("x")
            for c in (("add", "-A"), ("commit", "-qm", "autre"), ("push", "-q", "origin", "claude/deux:main")):
                g(deux, *c)
            self.assertIn("Publié sur main", lance(un, "fin", "passage 2"))
            self.assertTrue((un / "autre.txt").exists())
            # Deux agents ajoutent une ligne en parallèle : aucune ne se perd.
            for ou, n in ((deux, 3), (un, 4)):
                for c in (("name", "t"), ("email", "t@t")):
                    g(ou, "config", "user." + c[0], c[1])
                g(ou, "config", "commit.gpgsign", "false")
            lance(deux, "debut")
            for ou, n in ((deux, 3), (un, 4)):
                with open(ou / "state/passages.csv", "a") as f:
                    f.write(f"{n},2026-12-0{n}T08:00Z,explorer,,s,,r\n")
            for ou in (deux, un):
                self.assertIn("Publié sur main", lance(ou, "fin", "parallèle"))
            texte = (un / "state/passages.csv").read_text()
            self.assertTrue("\n3,2026" in texte and "\n4,2026" in texte)
            lance(deux, "debut")
            self.assertIn("2,2026-12-02", (deux / "state/passages.csv").read_text())
            self.assertNotIn("Relais repris", lance(deux, "debut"))


if __name__ == "__main__":
    unittest.main()
