"""Assemble site/data.json : tous les documents, une photo par jour ouvré, et la mesure des lecteurs."""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta

from quai.corpus import RACINE
from quai.mesure import tout
from quai.registre import photo
from quai.scenarios import ARTICLES, AUJOURDHUI, BESOINS, CO, DEBUT, documents


def main():
    docs = documents()
    source = "reference"
    ia = RACINE / "docs" / "lecture_ia.json"
    if ia.exists():
        faits = json.loads(ia.read_text("utf-8"))["faits"]
        docs, source = [{**d, "faits": faits.get(d["id"], [])} for d in docs], "ia"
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
        "historique": histo, "mesure": tout(),
        "photos": [{"date": p["date"], "besoins": p["besoins"], "relances": p["relances"], "etats": {k: {g: e[g] for g in garde} for k, e in p["etats"].items()}} for p in photos],
    }
    f = RACINE / "site" / "data.json"
    f.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"site/data.json : {f.stat().st_size // 1024} Ko, {len(photos)} jours, lecture : {source}")


if __name__ == "__main__":
    sys.exit(main())
