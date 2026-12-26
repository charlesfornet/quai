"""Un passage complet : relever, rattacher, lire, contrôler, mettre à jour la file, reconstruire le site.

    python -m quai.passe

Lancé tout seul par GitHub Actions. On peut le relancer autant de fois qu'on veut : un message n'est traité qu'une fois.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime

from quai import boite, lecteur_ia, lecteur_regles
from quai.controle import controler
from quai.corpus import RACINE
from quai.file import Tickets, traiter_relances, traiter_tri
from quai.rattachement import rattacher
from quai.registre import photo
from quai.scenarios import ARTICLES, AUJOURDHUI, BESOINS, CO, documents

ETAT = RACINE / "etat" / "etat.json"
MAX_PAR_JOUR = 80


def charger():
    vide = {"recus": [], "a_trier": [], "vus": [], "relances": {}, "compteur": {}}
    return vide | json.loads(ETAT.read_text("utf-8")) if ETAT.exists() else vide


def docs_reference():
    docs, p = documents(), RACINE / "docs" / "lecture_ia.json"
    if p.exists():
        faits = json.loads(p.read_text("utf-8"))["faits"]
        return [{**d, "faits": controler(faits.get(d["id"], []), CO[d["po"]], d, interne=True)} for d in docs], "ia"
    return docs, "reference"


def docs_recus(etat):
    """Dans la démo on est le 9 mars 2027 : un mail reçu est daté de ce jour-là. L'adresse des visiteurs n'est jamais gardée."""
    return [{"id": f"R-{d['cle']}", "po": d["po"], "date": AUJOURDHUI, "genre": "Mail", "canal": "mail", "de": d["de"], "objet": d["objet"], "texte": d["texte"],
             "faits": d["faits"], "direct": True} for d in etat["recus"] if d["po"]]


def masquer(adresse, commandes=CO):
    """On ne montre une adresse que si c'est celle d'un fournisseur connu. Sinon : « expéditeur non reconnu »."""
    return adresse if adresse in {c["contact"] for c in commandes.values()} else "expéditeur non reconnu"


def contexte(po, etats):
    e, c = etats[po], CO[po]
    lots = " ; ".join(f"{x['qte']} attendu(s) le {x['date']}" for x in e["lots"]) or "aucune date connue"
    return f"Commande {po} : {c['qte']} x {c['ref']} ({ARTICLES[c['ref']]}) chez {c['fournisseur']}. Reçu en état : {e['bon']}. {lots}."


def lire(doc, po, etats, cle_api):
    """L'IA si elle répond, sinon les règles. On note toujours qui a lu."""
    d = {**doc, "id": doc["cle"], "date": AUJOURDHUI, "genre": "Mail", "canal": "mail"}
    if cle_api:
        for _ in range(2):
            try:
                return controler(lecteur_ia.lire_doc(d, cle_api, contexte(po, etats)), CO[po], doc), "ia"
            except Exception as e:  # noqa: BLE001
                print(f"  lecture IA en échec : {type(e).__name__}", file=sys.stderr)
    return controler(lecteur_regles.lire_doc(d), CO[po], doc), "regles"


def passe(etat, nouveaux, choix=None, cle_api=None):
    """Le cœur, sans réseau de boîte ni de tickets : facile à tester."""
    base, _ = docs_reference()
    jour = datetime.now(UTC).date().isoformat()
    n = etat["compteur"].get(jour, 0)
    file = [(d, None) for d in nouveaux if d["cle"] not in etat["vus"]]
    for d in [d for d in etat["a_trier"] if d["cle"] in (choix or {})]:
        etat["a_trier"].remove(d)
        if choix[d["cle"]] != "ignorer":
            file.append((d, choix[d["cle"]]))
    for d, force in file:
        if not force and n >= MAX_PAR_JOUR:
            break  # le reste attend demain : il est toujours dans la boîte
        etats = photo(CO, base + docs_recus(etat), BESOINS, ARTICLES, AUJOURDHUI)["etats"]
        ouvertes = {p for p, e in etats.items() if e["statut"] not in ("recue", "annulee")}
        factures = {f["numero"]: p for p, e in etats.items() for f in e["factures"]}
        r = {"po": force, "pourquoi": "choisi par une personne", "candidats": [force]} if force else rattacher(d, CO, ARTICLES, ouvertes, factures)
        if not force:
            etat["vus"].append(d["cle"])
            n += 1
        d = {k: d.get(k) for k in ("cle", "objet", "texte", "recu")} | {"de": masquer(d["de"]) if "@" in d["de"] else d["de"], "pourquoi": r["pourquoi"]}
        if not r["po"]:
            etat["a_trier"].append(d | {"candidats": r["candidats"]})
            continue
        faits, lecteur = lire(d, r["po"], etats, cle_api)
        etat["recus"].append(d | {"po": r["po"], "faits": faits, "lecteur": lecteur})
    if n:
        etat["compteur"] = {jour: n}
    etat["vus"] = etat["vus"][-1000:]
    return etat


def remettre_a_zero(etat, nouveaux):
    """Oublie le contenu des mails, mais pas qu'on les a vus : sinon la boîte les ferait revenir."""
    etat["vus"] += [d["cle"] for d in nouveaux if d["cle"] not in etat["vus"]]
    etat["recus"], etat["a_trier"] = [], []


def main():
    etat, avant = charger(), None
    avant = json.dumps(etat, sort_keys=True)
    cle, t = os.environ.get("ANTHROPIC_API_KEY") or None, Tickets()
    try:
        nouveaux = boite.relever(set(etat["vus"]))
    except Exception as e:  # noqa: BLE001
        print(f"Boîte injoignable : {type(e).__name__}. Je continue avec ce que je sais.", file=sys.stderr)
        nouveaux = []
    if os.environ.get("QUAI_ZERO"):
        remettre_a_zero(etat, nouveaux)
        nouveaux = []
    choix = traiter_tri(t, etat, CO) if t.actif else {}
    passe(etat, nouveaux, choix, cle)
    if t.actif:
        traiter_tri(t, etat, CO)
        base, _ = docs_reference()
        p = photo(CO, base + docs_recus(etat), BESOINS, ARTICLES, AUJOURDHUI)
        if boite.adresse():
            t.preparer()
            traiter_relances(t, etat, p["relances"], CO, boite.envoyer)
    ETAT.parent.mkdir(exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1), "utf-8")
    change = json.dumps(etat, sort_keys=True) != avant
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"change={'oui' if change else 'non'}\n")
    print(f"{len(nouveaux)} nouveau(x), {len(etat['recus'])} rangé(s), {len(etat['a_trier'])} à trier, changement : {change}")


if __name__ == "__main__":
    main()
