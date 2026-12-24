"""Lecteur sans IA : expressions régulières et mots-clés. C'est le point de comparaison.

Il s'en sort bien sur les documents bien rangés et se trompe dès que l'information est dans une phrase.
"""
from __future__ import annotations

import re
from datetime import date

from quai.scenarios import ARTICLES

FR = {m: i for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(), 1)}
EN = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
MOIS = "|".join([*FR, *EN])


def dates(texte, annee):
    out = []
    for m in re.finditer(r"(\d{2})/(\d{2})/(\d{4})", texte):
        out.append((m.start(), m.end(), date(int(m[3]), int(m[2]), int(m[1])).isoformat()))
    for m in re.finditer(rf"\b(\d{{1,2}})(?:er)? ({MOIS})\b", texte, re.I):
        out.append((m.start(), m.end(), date(annee, (FR | EN)[m[2].lower()], int(m[1])).isoformat()))
    for m in re.finditer(rf"\b({'|'.join(EN)}) (\d{{1,2}})\b", texte, re.I):
        out.append((m.start(), m.end(), date(annee, EN[m[1].lower()], int(m[2])).isoformat()))
    return sorted(out)


def lire_doc(d: dict) -> list[dict]:
    t, faits = d["texte"], []
    plat = re.sub(r"[ \t]+", " ", t)

    def ajoute(type_, extrait, **k):
        faits.append({"type": type_, "ref": None, "qte": None, "date": None, "montant": None, "note": None, "extrait": extrait} | k)

    ref = next((r for r in ARTICLES if r in t), None)
    total = re.search(r"Total HT : ([\d  ]+,\d\d)", plat)
    montant = float(re.sub(r"[  ]", "", total[1]).replace(",", ".")) if total else None
    ligne = re.search(rf"^\s*{re.escape(ref)} .* (\d+) [\d  ]+,\d\d €", plat, re.M) if ref else None
    if "Bon de commande" in t:
        ajoute("commande", total[0], ref=ref, qte=int(ligne[1]) if ligne else None, montant=montant)
        return faits
    if t.lstrip().find("Facture n°") >= 0:
        ajoute("facture", total[0], ref=ref, qte=int(re.findall(r" (\d+)\s*$", next(x for x in plat.split("\n") if ref in x))[0]), montant=montant, note=re.search(r"Facture n° (\S+)", t)[1])
        m = re.search(r"Date de livraison : (\S+)", t)
        if m:
            ajoute("date_prevue", m[0], ref=ref, date=dates(m[0], 2027)[0][2])
        return faits
    m = re.search(r"Quantité livrée : (\d+)", t) or (re.search(r"Contenu : \S+ x (\d+)", t) if "Livré le" in t else None)
    if m:
        ajoute("reception", m[0], ref=ref, qte=int(m[1]), date=d["date"])
        return faits
    if re.search(r"douane|bloqu[ée]e?\b.*colis", t, re.I):
        ajoute("blocage", "douane", ref=ref, note="Retenu en douane")
        return faits
    if re.search(r"annul", t, re.I):
        ajoute("annulation", "annul", ref=ref)
    if re.search(r"\bRIB\b", t):
        ajoute("changement_rib", "RIB", note=d["de"])
    if re.search(r"défectueux|cassé|endommagé", t, re.I) and d["canal"] == "message":
        ajoute("defaut", "défectueux", ref=ref, qte=1)
    if re.search(r"livr|arriv|expected|delivery|recevr|réserv", t, re.I):
        ds = dates(t, 2027)
        if ds:
            a, b, iso = ds[0]
            n = re.search(rf"(\d+) (?:pcs |x )?(?:\w+ )?{re.escape(ref)}", t) if ref else None
            ajoute("date_prevue", t[max(0, a - 20):b], ref=ref, date=iso, qte=int(n[1]) if n else None)
    return faits
