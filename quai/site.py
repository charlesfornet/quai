"""Assemble site/data.json : tous les documents, une photo par jour ouvré, et la mesure des lecteurs."""
from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta

from quai.boite import alias
from quai.corpus import RACINE
from quai.mesure import mesurer_rattachement, tout
from quai.passe import charger, docs_recus, docs_reference
from quai.registre import photo
from quai.scenarios import ARTICLES, AUJOURDHUI, BESOINS, CO, DEBUT


def main():
    docs, source = docs_reference()
    etat = charger()
    docs = docs + docs_recus(etat)
    photos, d = [], date.fromisoformat(DEBUT)
    while d.isoformat() <= AUJOURDHUI:
        if d.weekday() < 5:
            photos.append(photo(CO, docs, BESOINS, ARTICLES, d.isoformat()))
        d += timedelta(days=1)
    histo = {p: e["historique"] for p, e in photos[-1]["etats"].items()}
    garde = ("statut", "raison", "bon", "manque", "lots", "alertes", "passee", "remplacee_par")
    out = {
        "source": source, "aujourdhui": AUJOURDHUI, "articles": ARTICLES, "besoins": BESOINS,
        "commandes": {p: {k: c[k] for k in ("fournisseur", "contact", "demandeur", "ref", "qte", "pu", "passee")} for p, c in CO.items()},
        "documents": {d["id"]: {k: d[k] for k in ("po", "date", "genre", "de", "objet", "texte")} for d in docs},
        "historique": histo, "mesure": tout(), "rattachement": mesurer_rattachement(), "examen": json.loads(ex.read_text("utf-8")) if (ex := RACINE / "docs" / "examen.json").exists() else None,
        "direct": {"adresse": alias(os.environ.get("QUAI_ADRESSE_PUBLIQUE")), "recus": [{k: d[k] for k in ("cle", "po", "objet", "recu", "pourquoi", "lecteur")} | {"faits": len(d["faits"])} for d in reversed(etat["recus"][-30:])],
                   "a_trier": [{k: d[k] for k in ("cle", "objet", "recu", "pourquoi", "candidats")} for d in etat["a_trier"][-30:]]},
        "photos": [{"date": p["date"], "besoins": p["besoins"], "relances": p["relances"], "etats": {k: {g: e[g] for g in garde} for k, e in p["etats"].items()}} for p in photos],
    }
    f = RACINE / "site" / "data.json"
    f.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"site/data.json : {f.stat().st_size // 1024} Ko, {len(photos)} jours, lecture : {source}")


if __name__ == "__main__":
    sys.exit(main())
