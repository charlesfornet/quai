"""Rien de ce que rend un lecteur n'entre dans le registre sans passer ici.

Un mail vient de l'extérieur : il peut être faux, bizarre ou écrit pour tromper l'IA. On vérifie chaque champ.
"""
from __future__ import annotations

import re
from datetime import date

TYPES = {"date_prevue", "reception", "defaut", "blocage", "deblocage", "remplacement", "annulation", "facture", "changement_rib"}


def _date(s):
    try:
        d = date.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    return s if 2026 <= d.year <= 2028 and len(s) == 10 else None


def _court(s, n=120):
    return re.sub(r"\s+", " ", s).strip()[:n] if isinstance(s, str) and s.strip() else None


def controler(faits: list[dict], commande: dict, doc: dict, interne: bool = False) -> list[dict]:
    """Garde les faits complets et plausibles pour cette commande. Un « commande » venu d'un mail est ignoré : on ne crée pas d'achat depuis l'extérieur.
    interne : documents de départ, où nos propres bons de commande ont le droit d'exister."""
    out = []
    for f in faits[:12]:
        t = f.get("type")
        if t not in (TYPES | {"commande"} if interne else TYPES) or not _court(f.get("extrait")):
            continue
        if f.get("ref") not in (None, commande["ref"]) and t != "remplacement":
            continue
        q = f.get("qte")
        q = q if isinstance(q, int) and not isinstance(q, bool) and 0 < q <= commande["qte"] else None
        d, m = _date(f.get("date")), f.get("montant")
        m = round(float(m), 2) if isinstance(m, (int, float)) and not isinstance(m, bool) and 0 < m < 1e7 else None
        if (t == "date_prevue" and not d) or (t == "facture" and not m) or (t in ("reception", "defaut") and not q):
            continue
        note = _court(f.get("note"))
        if t == "changement_rib":
            note = doc["de"]
        if t in ("facture", "remplacement") and not note:
            continue
        out.append({"type": t, "ref": commande["ref"], "qte": q, "date": d, "montant": m, "note": note, "extrait": f["extrait"].strip()[:300]})
    return out
