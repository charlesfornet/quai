"""La chaîne en direct, avec une fausse boîte, de faux tickets et des mails piégés. Aucun réseau."""
import json
import random
from email.message import EmailMessage

import pytest

from quai import boite, lecteur_ia, passe
from quai.controle import controler
from quai.file import DEBUT, FIN, traiter_relances, traiter_tri
from quai.rattachement import rattacher
from quai.registre import photo
from quai.scenarios import ARTICLES, AUJOURDHUI, BESOINS, CO, documents

A = "boite+quai@demo.example"


@pytest.fixture(autouse=True)
def adresse(monkeypatch):
    monkeypatch.setenv("QUAI_ADRESSE", "boite@demo.example")
    monkeypatch.setattr(passe, "docs_reference", lambda: (documents(), "reference"))  # les tests ne dépendent pas de ce que l'IA a lu


def courriel(texte, objet="Info livraison", de="Visiteur <visiteur@test.example>", mid="<a@test>", **entetes):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Message-ID"], m["Date"] = de, A, objet, mid, "Mon, 04 Jan 2027 10:00:00 +0100"
    for k, v in entetes.items():
        m[k.replace("_", "-")] = v
    m.set_content(texte)
    return m


class FausseBoite:
    def __init__(self, *messages):
        self.m = [m.as_bytes() for m in messages]

    def select(self, *a, **k):
        assert k.get("readonly")

    def uid(self, action, uid, quoi):
        if action == "search":
            assert f'TO "{A}"' in quoi
            return "OK", [b" ".join(str(i).encode() for i in range(len(self.m)))]
        b = self.m[int(uid)]
        return "OK", [b"1 (RFC822.SIZE %d)" % len(b)] if "SIZE" in quoi else [(b"1", b), b")"]

    def logout(self):
        pass


class FauxTickets:
    def __init__(self):
        self.t, self.com, self.rep = {}, {}, {}

    def ouverts(self, e):
        return [i for i in self.t.values() if i["state"] == "open" and e in {x["name"] for x in i["labels"]}]

    def creer(self, titre, corps, etiquettes):
        n = len(self.t) + 1
        self.t[n] = {"number": n, "title": titre, "body": corps, "state": "open", "labels": [{"name": e} for e in etiquettes]}
        return n

    def modifier(self, n, corps): self.t[n]["body"] = corps
    def commenter(self, n, x): self.com.setdefault(n, []).append(x)
    def fermer(self, n): self.t[n]["state"] = "closed"
    def reponses(self, n): return self.rep.get(n, [])


def neuf():
    return {"recus": [], "a_trier": [], "vus": [], "relances": {}, "compteur": {}}


def essai(etat):
    p = photo(CO, passe.docs_reference()[0] + passe.docs_recus(etat), BESOINS, ARTICLES, AUJOURDHUI)
    return p, {x["ref"]: x for x in p["besoins"][0]["lignes"]}


def test_un_mail_change_le_tableau():
    assert essai(neuf())[1]["BAT-48"]["verdict"] == "bloque"
    d = boite.relever(set(), FausseBoite(courriel("Bonjour, bonne nouvelle, vos 2 batteries seront livrées le 15 mars.")))
    e = passe.passe(neuf(), d)
    x = essai(e)[1]["BAT-48"]
    assert (x["verdict"], x["po"], x["doc"]) == ("attendu", "PO-101", f"R-{d[0]['cle']}")
    assert e["recus"][0]["de"] == "expéditeur non reconnu" and "visiteur@" not in json.dumps(e)


def test_jamais_deux_fois():
    b = FausseBoite(courriel("Vos 2 batteries seront livrées le 15 mars."))
    e = passe.passe(neuf(), boite.relever(set(), b))
    assert boite.relever(set(e["vus"]), b) == []
    d = boite.relever(set(), b)
    assert len(passe.passe(e, d)["recus"]) == 1


@pytest.mark.parametrize("m", [
    courriel("Je suis absent", Auto_Submitted="auto-replied"), courriel("Promo", List_Unsubscribe="<x>"), courriel("Alerte", de="no-reply@google.example"),
    courriel("à moi-même", de="boite@demo.example")])
def test_robots_ignores(m):
    assert boite.relever(set(), FausseBoite(m)) == []


def test_ancien_message_coupe():
    d = boite.convertir(courriel("Ce sera le 16 mars.\n\nLe lun. 8 mars 2027 à 10:00, Inès a écrit :\n> le 12 mars ?").as_bytes())
    assert d["texte"] == "Ce sera le 16 mars."


def test_pdf_joint_lu():
    m = courriel("Voir la pièce jointe.")
    m.add_attachment((passe.RACINE / "docs/boite/PO-101-03.pdf").read_bytes(), maintype="application", subtype="pdf", filename="f.pdf")
    assert "V-2210" in boite.convertir(m.as_bytes())["texte"]


def test_pdf_casse():
    m = courriel("Voir la pièce jointe.")
    m.add_attachment(b"pas un pdf", maintype="application", subtype="pdf", filename="f.pdf")
    assert boite.convertir(m.as_bytes())["texte"] == "Voir la pièce jointe."


def test_doute_va_au_tri_puis_range():
    e, t = neuf(), FauxTickets()
    passe.passe(e, boite.relever(set(), FausseBoite(courriel("Bonjour, votre colis arrivera le 16 mars."))))
    assert len(e["a_trier"]) == 1 and not e["recus"]
    assert traiter_tri(t, e, CO) == {}
    n = e["a_trier"][0]["ticket"]
    assert "16 mars" not in t.t[n]["body"]
    t.rep[n] = ["C'est la po-104"]
    passe.passe(e, [], traiter_tri(t, e, CO))
    assert e["recus"][0]["po"] == "PO-104" and not e["a_trier"] and t.t[n]["state"] == "closed"


def test_relance_part_seulement_si_validee():
    e, t, partis = neuf(), FauxTickets(), []
    r = essai(e)[0]["relances"]
    env = lambda a, o, c: partis.append((a, o, c)) or a
    traiter_relances(t, e, r, CO, env)
    assert not partis and len(t.t) == len(r)
    traiter_relances(t, e, r, CO, env)
    assert len(t.t) == len(r), "pas de ticket en double"
    n = e["relances"]["PO-101"]["ticket"]
    t.t[n]["body"] = f"**À :** pirate@mal.example\n{DEBUT}\nTexte corrigé\n{FIN}"
    t.t[n]["labels"].append({"name": "envoyer"})
    traiter_relances(t, e, r, CO, env)
    traiter_relances(t, e, r, CO, env)
    assert [(a, c) for a, _, c in partis] == [("commandes@voltamer.example", "Texte corrigé")]


def test_envoi_rate_puis_repris():
    e, t = neuf(), FauxTickets()
    r = essai(e)[0]["relances"]
    traiter_relances(t, e, r, CO, None)
    n = e["relances"]["PO-101"]["ticket"]
    t.t[n]["labels"].append({"name": "envoyer"})

    def casse(*a):
        raise OSError
    traiter_relances(t, e, r, CO, casse)
    assert t.t[n]["state"] == "open"
    traiter_relances(t, e, r, CO, lambda a, o, c: a)
    assert t.t[n]["state"] == "closed"


def test_relance_fermee_si_debloquee():
    e, t = neuf(), FauxTickets()
    traiter_relances(t, e, essai(e)[0]["relances"], CO, None)
    n = e["relances"]["PO-101"]["ticket"]
    passe.passe(e, boite.relever(set(), FausseBoite(courriel("Vos 2 batteries seront livrées le 15 mars."))))
    traiter_relances(t, e, essai(e)[0]["relances"], CO, None)
    assert t.t[n]["state"] == "closed"


def test_ia_en_panne_les_regles_prennent_le_relais(monkeypatch):
    def panne(*a):
        raise RuntimeError
    monkeypatch.setattr(lecteur_ia, "lire_doc", panne)
    e = passe.passe(neuf(), boite.relever(set(), FausseBoite(courriel("Vos 2 batteries seront livrées le 15 mars."))), cle_api="x")
    assert e["recus"][0]["lecteur"] == "regles" and e["recus"][0]["faits"]


def test_ia_recoit_la_date_connue(monkeypatch):
    vu = {}

    def fausse(d, cle, contexte):
        vu["c"] = contexte
        return [{"type": "date_prevue", "ref": "CAI-120", "qte": None, "date": "2027-03-16", "montant": None, "note": None, "extrait": "cinq jours de retard"}]
    monkeypatch.setattr(lecteur_ia, "lire_doc", fausse)
    e = passe.passe(neuf(), boite.relever(set(), FausseBoite(courriel("Les caisses de transport auront cinq jours de retard."))), cle_api="x")
    assert "2 attendu(s) le 2027-03-11" in vu["c"]
    assert essai(e)[1]["CAI-120"]["verdict"] == "serre"


def test_plafond_du_jour():
    ms = [courriel("Vos 2 batteries seront livrées le 15 mars.", mid=f"<{i}@t>") for i in range(20)]
    e = neuf()
    e["compteur"] = {passe.datetime.now(passe.UTC).date().isoformat(): passe.MAX_PAR_JOUR - 5}
    assert len(passe.passe(e, boite.relever(set(), FausseBoite(*ms)))["recus"]) == 5


def test_faits_abimes_jamais_dans_le_registre():
    doc = {"de": "x@y.example"}
    mauvais = [{"type": "date_prevue", "date": "demain", "extrait": "a"}, {"type": "facture", "montant": None, "note": "F", "extrait": "a"},
               {"type": "reception", "qte": 9999, "extrait": "a"}, {"type": "commande", "qte": 6, "extrait": "a"}, {"type": "payer", "extrait": "a"},
               {"type": "date_prevue", "date": "2027-03-15", "ref": "PC-14", "extrait": "a"}, {"type": "blocage", "extrait": ""}]
    assert controler(mauvais, CO["PO-101"], doc) == []


def test_n_importe_quels_faits_ne_cassent_rien():
    al = random.Random(7)
    types = ["date_prevue", "reception", "defaut", "blocage", "deblocage", "remplacement", "annulation", "facture", "changement_rib"]
    base = passe.docs_reference()[0]
    for _ in range(300):
        e = neuf()
        for i in range(al.randint(1, 6)):
            po = al.choice(list(CO))
            fs = [{"type": al.choice(types), "ref": None, "qte": al.choice([None, 1, 2, 5, 100]), "date": al.choice([None, "2027-03-0", "2027-03-10", "2027-02-01", "2027-06-01"]),
                   "montant": al.choice([None, 0, 12.5, 7776]), "note": al.choice([None, "X-1", ""]), "extrait": "a"} for _ in range(al.randint(1, 5))]
            e["recus"].append({"cle": str(i), "po": po, "de": "?", "objet": "o", "texte": "a", "faits": controler(fs, CO[po], {"de": "?"})})
        photo(CO, base + passe.docs_recus(e), BESOINS, ARTICLES, AUJOURDHUI)


def test_facture_connue_retrouve_la_commande():
    d = {"de": "", "objet": "Votre règlement", "texte": "Merci de régler la facture AK-204."}
    assert rattacher(d, CO, ARTICLES)["po"] is None
    assert rattacher(d, CO, ARTICLES, None, {"AK-204": "PO-120"})["po"] == "PO-120"


@pytest.mark.parametrize("vers", ["boite@demo.example", "autre+quai@demo.example", "boite+quaix@demo.example"])
def test_le_reste_de_la_boite_est_ignore(vers):
    """Même si le serveur renvoyait un message privé par erreur, il est jeté."""
    m = courriel("Ton code de connexion est 123456. Vos 2 batteries seront livrées le 15 mars.")
    m.replace_header("To", vers)
    assert boite.relever(set(), FausseBoite(m)) == []


def test_alias():
    assert boite.alias("Nom@gmail.com") == boite.alias("nom+quai@gmail.com") == "nom+quai@gmail.com"


def test_remise_a_zero():
    b = FausseBoite(courriel("Vos 2 batteries seront livrées le 15 mars."))
    e = passe.passe(neuf(), boite.relever(set(), b))
    passe.remettre_a_zero(e, [])
    passe.passe(e, boite.relever(set(e["vus"]), b))
    assert essai(e)[1]["BAT-48"]["verdict"] == "bloque" and not e["recus"]
