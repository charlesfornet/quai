"""De quelle commande parle ce document ? Des indices comptés, et le droit de dire « je ne sais pas ».

Indices : numéro de commande écrit, adresse ou domaine de l'expéditeur, référence, mots de l'article, nom du fournisseur.
Il faut un gagnant net. Sinon le document va dans la pile « à trier », et une personne choisit.
"""
from __future__ import annotations

import re
import unicodedata

SEUIL, ECART = 3, 2
BANAL = {"location", "etanche", "essai", "coffret", "cable", "carte", "support", "pour", "broches", "pouces", "pales", "avec", "repere", "bateau", "acces", "client", "joint", "achat"}
GARDER = {"joint", "carte", "cable", "support", "bateau", "coffret"}  # courts mais parlants : comptent, à moitié


def plat(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def mots(s: str) -> set[str]:
    return {m.rstrip("sx") for m in re.findall(r"[a-z]{4,}", plat(s))}


def domaine(adresse: str) -> str:
    m = re.search(r"@([\w.-]+)", adresse or "")
    return m[1].lower() if m else ""


def points(doc: dict, commandes: dict, articles: dict, ouvertes: set[str] | None = None, factures: dict[str, str] | None = None) -> dict[str, list]:
    """Pour chaque commande : [points, raisons]."""
    texte = f"{doc['objet']}\n{doc['texte']}"
    dans, out = mots(texte), {}
    for po, c in commandes.items():
        p, r = 0, []
        if doc["de"] and c["contact"].lower() in doc["de"].lower():
            p, r = p + 3, [*r, "adresse du fournisseur"]
        elif domaine(doc["de"]) and domaine(doc["de"]) == domaine(c["contact"]) and "mareo" not in domaine(doc["de"]):
            p, r = p + 2, [*r, "domaine du fournisseur"]
        if c["ref"].lower() in texte.lower():
            p, r = p + 3, [*r, "référence"]
        else:
            communs = mots(articles[c["ref"]]) & dans
            forts = {m for m in communs if m not in BANAL}
            if forts:
                p, r = p + 3, [*r, "article : " + ", ".join(sorted(forts))]
            elif communs & GARDER:
                p, r = p + 1, [*r, "article : " + ", ".join(sorted(communs & GARDER))]
        if plat(c["fournisseur"]) in plat(texte + " " + doc["de"]):
            p, r = p + 2, [*r, "nom du fournisseur"]
        if any(po == q and num.lower() in texte.lower() for num, q in (factures or {}).items()):
            p, r = p + 4, [*r, "numéro de facture connu"]
        if p and ouvertes is not None and po not in ouvertes:
            p, r = p - 2, [*r, "commande déjà terminée"]
        if p > 0:
            out[po] = [p, r]
    return out


def rattacher(doc: dict, commandes: dict, articles: dict, ouvertes: set[str] | None = None, factures: dict[str, str] | None = None) -> dict:
    cites = [p for p in dict.fromkeys(re.findall(r"PO-\d{3}", f"{doc['objet']} {doc['texte']}".upper())) if p in commandes]
    if len(cites) == 1:
        return {"po": cites[0], "pourquoi": "numéro écrit dans le document", "candidats": cites}
    s = points(doc, commandes, articles, ouvertes, factures)
    if cites:
        s = {p: s.get(p, [0, []]) for p in cites}
    rang = sorted(s, key=lambda p: -s[p][0])
    if rang and s[rang[0]][0] >= SEUIL and (len(rang) == 1 or s[rang[0]][0] - s[rang[1]][0] >= ECART):
        return {"po": rang[0], "pourquoi": ", ".join(s[rang[0]][1]), "candidats": rang[:3]}
    return {"po": None, "pourquoi": "plusieurs commandes possibles" if rang else "aucun indice", "candidats": rang[:4]}
