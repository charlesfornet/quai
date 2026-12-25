"""Les réponses attendues sont écrites à la main ici, indépendamment du moteur."""
from datetime import date, timedelta

import pytest

from quai.corpus import lire
from quai.lecteur_ia import garder
from quai.registre import ouvre_avant, photo
from quai.scenarios import ARTICLES, AUJOURDHUI, BESOINS, CO, DEBUT, documents

DOCS = documents()
P = photo(CO, DOCS, BESOINS, ARTICLES, AUJOURDHUI)

# commande : (statut, reçus en état, dernière date attendue, alertes)
ATTENDU = {
    "PO-101": ("partielle", 4, "2027-03-19", {"trop_facture", "contradiction"}), "PO-102": ("recue", 12, None, set()),
    "PO-103": ("recue", 100, None, set()), "PO-104": ("bloquee", 0, None, set()), "PO-105": ("partielle", 3, "2027-03-16", {"trop_facture"}),
    "PO-106": ("silence", 0, None, set()), "PO-107": ("recue", 5, None, set()), "PO-108": ("en_route", 0, "2027-03-19", set()),
    "PO-109": ("recue", 8, None, set()), "PO-110": ("partielle", 0, "2027-03-17", {"contradiction"}), "PO-111": ("recue", 3, None, set()),
    "PO-112": ("en_route", 0, "2027-03-12", set()), "PO-113": ("recue", 3, None, set()), "PO-114": ("recue", 3, None, set()),
    "PO-115": ("en_route", 0, "2027-03-24", {"prix"}), "PO-116": ("en_route", 0, "2027-04-02", set()), "PO-117": ("en_route", 0, "2027-03-19", {"doublon"}),
    "PO-118": ("annulee", 0, None, set()), "PO-119": ("en_route", 0, "2027-03-23", set()), "PO-120": ("en_route", 0, "2027-03-22", {"rib"}),
    "PO-121": ("partielle", 3, "2027-03-26", set()), "PO-122": ("recue", 1, None, set()), "PO-123": ("en_route", 0, "2027-03-11", set()),
    "PO-124": ("en_route", 0, "2027-03-12", set()),
}


@pytest.mark.parametrize("po", CO)
def test_etat_final(po):
    e = P["etats"][po]
    statut, bon, fin, alertes = ATTENDU[po]
    assert (e["statut"], e["bon"], {a["type"] for a in e["alertes"]}) == (statut, bon, alertes)
    if fin:
        assert max(x["date"] for x in e["lots"]) == fin


def test_verdicts():
    v = {b["id"]: b for b in P["besoins"]}
    assert {k: b["verdict"] for k, b in v.items()} == {"essai": "pas_pret", "arrivees": "pas_pret", "serie": "pas_pret"}
    assert {x["ref"] for x in v["essai"]["lignes"] if x["verdict"] == "bloque"} == {"BAT-48", "ANT-IR", "LOC-BAT"}
    assert [x["ref"] for x in v["arrivees"]["lignes"] if x["verdict"] == "bloque"] == ["PC-14"]


def test_chaque_fait_est_prouve():
    for d in DOCS:
        for f in d["faits"]:
            assert f["extrait"] in d["texte"], d["id"]


def test_fichiers_fideles():
    """Le texte relu dans les .pdf, .eml et .json contient bien les preuves (aux espaces près)."""
    n = lambda s: " ".join(s.split())  # noqa: E731
    lus = {d["id"]: n(d["texte"]) for d in lire()}
    assert len(lus) == len(DOCS)
    for d in DOCS:
        for f in d["faits"]:
            assert n(f["extrait"]) in lus[d["id"]], d["id"]


def test_tous_les_jours_se_rejouent():
    d = date.fromisoformat(DEBUT)
    while d.isoformat() <= AUJOURDHUI:
        p = photo(CO, DOCS, BESOINS, ARTICLES, d.isoformat())
        for e in p["etats"].values():
            assert all(h["date"] <= d.isoformat() for h in e["historique"])
        d += timedelta(days=1)


def test_un_blocage_n_est_jamais_pret():
    for b in P["besoins"]:
        for x in b["lignes"]:
            if x["verdict"] in ("bloque", "inconnu") and x["po"]:
                assert x["texte"] and x["doc"]


def test_fait_invente_jete():
    vrai = {"extrait": "Livraison  le 12 MARS"}
    faux = {"extrait": "Livraison le 14 mars"}
    assert garder([vrai, faux, {"extrait": ""}], "Bonjour,\nlivraison le 12 mars.") == [vrai]


def test_dernier_jour_ouvre():
    assert ouvre_avant("2027-03-15") == "2027-03-12"


def test_reservation_le_jour_meme():
    """Le 5 mars, le bateau est réservé pour le bon jour ; le 9, le loueur parle du lendemain."""
    def bateau(au):
        essai = photo(CO, DOCS, BESOINS, ARTICLES, au)["besoins"][0]
        return next(x for x in essai["lignes"] if x["ref"] == "LOC-BAT")["verdict"]
    assert bateau("2027-03-05") == "attendu"
    assert bateau("2027-03-09") == "bloque"


def _sans(doc_id):
    return photo(CO, [{**d, "faits": [] if d["id"] == doc_id else d["faits"]} for d in DOCS], BESOINS, ARTICLES, AUJOURDHUI)


def test_message_pas_compris_ne_passe_jamais_en_silence():
    """Le mail « comptez plutôt le 19 » n'est pas compris : Quai ne doit pas dire que les batteries arrivent à temps."""
    p = _sans("PO-101-06")
    x = next(x for x in p["besoins"][0]["lignes"] if x["ref"] == "BAT-48")
    assert (x["verdict"], x["doc"]) == ("inconnu", "PO-101-06")


def test_livraison_annoncee_deux_fois():
    docs = [{**d, "faits": [*d["faits"], {"type": "reception", "ref": "BAT-48", "qte": 4, "date": None, "montant": None, "note": None, "extrait": "4 batteries reçues"}]}
            if d["id"] == "PO-101-05" else d for d in DOCS]
    assert photo(CO, docs, BESOINS, ARTICLES, AUJOURDHUI)["etats"]["PO-101"]["bon"] == 4
