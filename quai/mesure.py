"""Mesure un lecteur : combien de faits trouvés, combien inventés, et surtout combien de commandes finissent avec le bon état."""
from __future__ import annotations

import json
from collections import Counter

from quai import lecteur_regles
from quai.corpus import RACINE, lire
from quai.registre import photo
from quai.scenarios import ARTICLES, AUJOURDHUI, BESOINS, CO, documents


def meme(a: dict, v: dict, qte_commande: int) -> bool:
    if a["type"] != v["type"]:
        return False
    if v["type"] in ("date_prevue",) and a["date"] != v["date"]:
        return False
    if v["type"] == "facture" and (a["montant"] != v["montant"] or a["note"] != v["note"]):
        return False
    if v["type"] == "remplacement" and a["note"] != v["note"]:
        return False
    if v["qte"] is None:
        return True
    return a["qte"] == v["qte"] or (a["qte"] is None and v["qte"] == qte_commande)


def resume(e):
    return (e["statut"], e["bon"], tuple(sorted((x["qte"], x["date"]) for x in e["lots"])), tuple(sorted({a["type"] for a in e["alertes"]})))


def mesurer(nom: str, faits: dict[str, list]) -> dict:
    ref = documents()
    ok, total, trouves, inventes, rates = Counter(), Counter(), 0, 0, []
    for d in ref:
        reste = list(faits.get(d["id"], []))
        for v in d["faits"]:
            total[v["type"]] += 1
            i = next((i for i, a in enumerate(reste) if meme(a, v, CO[d["po"]]["qte"])), None)
            if i is None:
                rates.append({"doc": d["id"], "po": d["po"], "type": v["type"], "extrait": v["extrait"]})
            else:
                reste.pop(i)
                ok[v["type"]] += 1
                trouves += 1
        inventes += len(reste)
    lus = [{**d, "faits": faits.get(d["id"], [])} for d in ref]
    a, b = (photo(CO, x, BESOINS, ARTICLES, AUJOURDHUI) for x in (lus, ref))
    fausses = [p for p in CO if resume(a["etats"][p]) != resume(b["etats"][p])]
    return {"nom": nom, "faits": sum(total.values()), "trouves": trouves, "inventes": inventes, "rates": rates,
            "commandes": len(CO), "commandes_justes": len(CO) - len(fausses), "commandes_fausses": fausses,
            "verdicts": {x["id"]: x["verdict"] for x in a["besoins"]}}


def mesurer_rattachement() -> dict:
    """Le test dur : on efface le numéro de commande de chaque document et on regarde s'il retrouve la bonne."""
    import re

    from quai.rattachement import rattacher
    bon, tri, faux = 0, 0, []
    for d in lire():
        vrai = d["id"][:6]
        x = {**d, "objet": re.sub(r"PO-\d{3}", "", d["objet"]), "texte": re.sub(r"PO-\d{3}", "", d["texte"])}
        po = rattacher(x, CO, ARTICLES)["po"]
        bon, tri = bon + (po == vrai), tri + (po is None)
        if po and po != vrai:
            faux.append({"doc": d["id"], "choisi": po})
    return {"total": bon + tri + len(faux), "bons": bon, "a_trier": tri, "faux": faux}


def tout() -> list[dict]:
    out = [mesurer("Sans IA", {d["id"]: lecteur_regles.lire_doc(d) for d in lire()})]
    p = RACINE / "docs" / "lecture_ia.json"
    if p.exists():
        j = json.loads(p.read_text("utf-8"))
        out.append(mesurer(f"Avec IA ({j['modele']})", j["faits"]))
    return out


if __name__ == "__main__":
    for m in tout():
        print(f"{m['nom']} : {m['trouves']}/{m['faits']} faits, {m['inventes']} inventés, {m['commandes_justes']}/{m['commandes']} commandes justes")
        print("  fausses :", ", ".join(m["commandes_fausses"]))
    r = mesurer_rattachement()
    print(f"Rattachement sans numéro : {r['bons']}/{r['total']} justes, {r['a_trier']} à trier, {len(r['faux'])} faux {r['faux']}")
