"""Le registre : à partir des faits lus dans les documents, reconstitue l'état de chaque commande à une date donnée.

Aucune IA ici. Mêmes faits, même résultat, et chaque conclusion garde le document qui la prouve.

Règles, dans l'ordre :
1. Une réception constatée l'emporte sur toute promesse.
2. Entre deux dates promises, la plus récente du fournisseur ou du transporteur gagne.
3. La date écrite sur une facture ne remplace jamais une promesse : si elle diffère, on signale la contradiction.
4. Un blocage (douane, accord attendu) suspend la date tant qu'il n'est pas levé.
5. Deux documents du même jour qui annoncent la même quantité parlent de la même livraison.
6. Un message qui parle de date ou d'incident et dont on n'a rien tiré suspend la conclusion.
7. Dans le doute, on ne dit pas « prêt ».
"""
from __future__ import annotations

import re
from datetime import date, timedelta

SILENCE_JOURS = 10
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
JOURS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()


# Un message qui parle de date ou d'incident, et dont on n'a rien tiré : il faut qu'une personne le lise.
PARLANT = re.compile(r"\b\d{1,2}(er)? ?(jan|fév|mar|avr|mai|juin|juil|ao|sep|oct|nov|déc)|\ble \d{1,2}\b|\d{2}/\d{2}|retard|report|décal|annul|imposs|souci|problème|rupture|delay|late\b|cancel", re.I)


def jour(iso, semaine=True):
    d = date.fromisoformat(iso)
    n = "1er" if d.day == 1 else str(d.day)
    return (JOURS[d.weekday()] + " " if semaine else "") + f"{n} {MOIS[d.month - 1]}"


def pluriel(n, mot):
    return f"{n} {mot}" + ("s" if n > 1 and not mot.endswith(("s", "x")) else "")


def etat(commande: dict, docs: list[dict], au: str) -> dict:
    """docs : documents datés au plus tard de `au`, chacun avec ses faits."""
    q = commande["qte"]
    e = {"po": commande["po"], "recu": 0, "defaut": 0, "lots": [], "blocage": None, "annulee": None, "remplacee_par": None,
         "alertes": [], "a_relire": None, "factures": [], "historique": [], "passee": False, "bloc_doc": None}
    date_facture, vues = None, []
    for d in [d for d in docs if d["date"] <= au]:
        promesses = []
        if not d["faits"] and d["genre"] in ("Mail", "Suivi de colis") and PARLANT.search(d["texte"]):
            e["a_relire"] = {"doc": d["id"], "extrait": PARLANT.search(d["texte"])[0]}
            e["historique"].append({"date": d["date"], "texte": "Message pas compris, à lire", "ton": "mal", **e["a_relire"]})
        for x in d["faits"]:
            t = x["type"]
            src = {"doc": d["id"], "extrait": x["extrait"]}
            if t == "commande":
                e["passee"] = True
                e["historique"].append({"date": d["date"], "texte": f"Commande de {x['qte'] or q}", **src})
            elif t == "date_prevue":
                if d["genre"] == "Facture":
                    date_facture = {"date": x["date"], **src}
                else:
                    promesses.append((x, src))
            elif t == "reception":
                n = x["qte"] or 0
                if any(v == (d["date"], n) for v in vues):  # le bon de livraison, puis un collègue qui l'annonce : une seule livraison
                    continue
                if e["recu"] + n > q + e["defaut"]:  # plus que commandé : quelqu'un reparle d'une livraison déjà comptée
                    continue
                vues.append((d["date"], n))
                e["recu"] += n
                e["historique"].append({"date": d["date"], "texte": f"{n} reçu{'s' if n > 1 else ''} sur {q}", "ton": "ok", **src})
                reste = n
                for lot in e["lots"]:
                    pris = min(lot["qte"], reste)
                    lot["qte"] -= pris
                    reste -= pris
                e["lots"] = [x for x in e["lots"] if x["qte"]]
            elif t == "defaut" and e["defaut"] >= (x["qte"] or 1) and any(y["type"] == "date_prevue" for y in d["faits"]):
                continue  # le fournisseur accuse réception du retour et annonce le remplaçant : ce n'est pas un nouveau défaut
            elif t == "defaut":
                e["defaut"] += x["qte"] or 1
                e["historique"].append({"date": d["date"], "texte": f"{x['qte'] or 1} défectueux", "ton": "mal", **src})
            elif t == "blocage" and any(y["type"] == "date_prevue" for y in d["faits"]):
                e["historique"].append({"date": d["date"], "texte": x["note"] or "Retard annoncé", "ton": "mal", **src})  # un souci, mais une date : pas un blocage
            elif t == "blocage":
                e["blocage"] = {"note": x["note"], "date": d["date"], **src}
                e["historique"].append({"date": d["date"], "texte": x["note"] or "Livraison bloquée", "ton": "mal", **src})
            elif t == "deblocage":
                e["blocage"] = None
                e["historique"].append({"date": d["date"], "texte": "Accord donné", "ton": "ok", **src})
            elif t == "remplacement":
                e["remplacee_par"] = x["note"]
                e["historique"].append({"date": d["date"], "texte": f"Référence remplacée par {x['note']}", **src})
            elif t == "annulation":
                e["annulee"] = {"date": d["date"], **src}
                e["lots"] = []
                e["historique"].append({"date": d["date"], "texte": "Annulée par le fournisseur", "ton": "mal", **src})
            elif t == "facture":
                e["factures"].append({"numero": x["note"], "montant": x["montant"], "qte": x["qte"], "date": d["date"], **src})
                e["historique"].append({"date": d["date"], "texte": f"Facture {x['note']}", **src})
            elif t == "changement_rib":
                e["alertes"].append({"type": "rib", "titre": "Changement de RIB suspect", "date": d["date"], "bloque_paiement": True,
                                     "texte": f"Le mail vient de {x['note']}, une adresse différente de celle du fournisseur ({commande['contact']}). Ne rien payer avant de l'avoir appelé au numéro habituel.",
                                     "montant": sum(y["montant"] for y in e["factures"]), **src})
                e["historique"].append({"date": d["date"], "texte": "Demande de changement de RIB", "ton": "mal", **src})
        if promesses:
            e["a_relire"] = None
            manque = q - (e["recu"] - e["defaut"])
            avant = max((x["date"] for x in e["lots"]), default=None)
            lots = [{"qte": x["qte"] or manque, "date": x["date"], **s} for x, s in promesses]
            total = sum(x["qte"] for x in lots)
            if total >= manque or not e["lots"]:
                e["lots"] = lots
            else:
                a_retirer = total
                for lot in sorted(e["lots"], key=lambda x: x["date"], reverse=True):
                    pris = min(lot["qte"], a_retirer)
                    lot["qte"] -= pris
                    a_retirer -= pris
                e["lots"] = [x for x in e["lots"] if x["qte"]] + lots
            apres = max(x["date"] for x in lots)
            for x in lots:
                glisse = avant and x["date"] > avant
                texte = (f"{x['qte']} attendu{'s' if x['qte'] > 1 else ''} {jour(x['date'])}" if x["qte"] != q or len(lots) > 1 else f"Livraison promise {jour(x['date'])}")
                e["historique"].append({"date": d["date"], "texte": texte + (f" au lieu du {jour(avant, False)}" if glisse else ""),
                                        "ton": "mal" if glisse else None, "doc": x["doc"], "extrait": x["extrait"]})
            e["glissement"] = {"de": avant, "a": apres} if avant and apres > avant else e.get("glissement")
    e["bon"] = e["recu"] - e["defaut"]
    e["manque"] = max(0, q - e["bon"])
    if e["annulee"]:
        e["manque"] = 0
    if e["a_relire"] and e["manque"]:
        e["alertes"].append({"type": "a_relire", "titre": "Message à lire", "date": au, "texte": "Un message parle d'une date ou d'un souci, et Quai ne l'a pas compris. Il ne conclut rien tant que personne ne l'a lu.", **e["a_relire"]})
    _alertes(e, commande, date_facture, au)
    e["statut"], e["raison"] = _statut(e, commande, au)
    return e


def _alertes(e, c, date_facture, au):
    a = e["alertes"]
    prevu = c["pu"]
    for i, fa in enumerate(e["factures"]):
        autres = [x for x in e["factures"][:i] if x["montant"] == fa["montant"] and x["numero"] != fa["numero"]]
        if autres:
            a.append({"type": "doublon", "titre": "Facture en double", "date": fa["date"], "bloque_paiement": True, "montant": fa["montant"],
                      "texte": f"{fa['numero']} et {autres[0]['numero']} : même commande, même montant.", "doc": fa["doc"], "extrait": fa["extrait"], "doc2": autres[0]["doc"]})
        attendu = round((fa["qte"] or c["qte"]) * prevu, 2)
        if abs(fa["montant"] - attendu) > 0.01 * attendu:
            pc = round((fa["montant"] / attendu - 1) * 100)
            a.append({"type": "prix", "titre": "Prix différent du bon de commande", "date": fa["date"], "bloque_paiement": True, "montant": round(fa["montant"] - attendu, 2),
                      "texte": f"Facturé {fa['montant']:.0f} € pour {attendu:.0f} € commandés, soit {pc:+d} %.", "doc": fa["doc"], "extrait": fa["extrait"]})
        if e["recu"] and (fa["qte"] or 0) > e["bon"]:
            n = fa["qte"] - e["bon"]
            a.append({"type": "trop_facture", "titre": "Facturé plus que reçu", "date": fa["date"], "bloque_paiement": True, "montant": round(n * prevu, 2),
                      "texte": f"{fa['qte']} facturés, {e['bon']} reçus en état.", "doc": fa["doc"], "extrait": fa["extrait"]})
    if date_facture and e["lots"]:
        derniere = max(e["lots"], key=lambda x: x["date"])
        if derniere["date"] != date_facture["date"]:
            a.append({"type": "contradiction", "titre": "Deux dates différentes", "date": au,
                      "texte": f"La facture dit {jour(date_facture['date'], False)}, le fournisseur dit {jour(derniere['date'], False)}. On retient le fournisseur.",
                      "doc": date_facture["doc"], "extrait": date_facture["extrait"], "doc2": derniere["doc"]})


def _statut(e, c, au):
    if not e["passee"]:
        return "a_venir", "Pas encore commandé"
    if e["annulee"]:
        return "annulee", "Annulée par le fournisseur"
    if not e["manque"]:
        return "recue", "Tout est là"
    if e["blocage"]:
        return "bloquee", e["blocage"]["note"] or "Livraison bloquée"
    if not e["lots"]:
        age = (date.fromisoformat(au) - date.fromisoformat(c["passee"])).days
        if e["recu"]:
            return "silence", f"Il en manque {e['manque']}, sans date"
        return ("silence", f"Aucune date depuis {age} jours") if age >= SILENCE_JOURS else ("attente", "Confirmation attendue")
    fin = max(x["date"] for x in e["lots"])
    if min(x["date"] for x in e["lots"]) < au:
        return "retard", f"Attendu {jour(min(x['date'] for x in e['lots']))}, toujours pas là"
    if e["recu"] or len(e["lots"]) > 1:
        return "partielle", f"{e['bon']} sur {c['qte']}, le reste {jour(fin)}"
    return "en_route", f"Prévu {jour(fin)}"


def besoin(b: dict, commandes: dict, etats: dict, au: str) -> dict:
    """Prêt, à surveiller ou pas prêt, ligne par ligne."""
    limite = (date.fromisoformat(b["date"]) - timedelta(days=b["marge"])).isoformat()
    lignes = []
    for ref, n in b["lignes"].items():
        pos = [p for p, c in commandes.items() if c["ref"] == ref and etats[p]["statut"] != "annulee"]
        la = sum(etats[p]["bon"] for p in pos)
        lots = sorted((lot | {"po": p} for p in pos for lot in etats[p]["lots"] if not etats[p]["blocage"]), key=lambda x: x["date"])
        service = ref.startswith("LOC")  # une réservation doit tomber le jour même, ni avant ni après
        a_temps = la + sum(x["qte"] for x in lots if (x["date"] == b["date"] if service else au <= x["date"] <= limite))
        s = next((etats[p] for p in pos if etats[p]["statut"] in ("bloquee", "silence", "retard")), None)
        principal = pos[0] if pos else next((p for p, c in commandes.items() if c["ref"] == ref), None)
        ligne = {"ref": ref, "besoin": n, "la": min(la, n), "po": s["po"] if s else (lots[-1]["po"] if lots else principal)}
        if la >= n:
            ligne |= {"verdict": "la", "texte": "Sur place"}
        elif a_temps >= n and any(etats[p]["a_relire"] and etats[p]["manque"] for p in pos):
            p = next(p for p in pos if etats[p]["a_relire"] and etats[p]["manque"])
            ligne |= {"verdict": "inconnu", "po": p, "texte": "Un message pas compris, à lire avant de conclure", **etats[p]["a_relire"]}
        elif a_temps >= n:
            cumul, quand = la, None
            for x in lots:
                if cumul < n:
                    cumul, quand = cumul + x["qte"], x
            ecart = (date.fromisoformat(b["date"]) - date.fromisoformat(quand["date"])).days
            serre = ecart <= 2 and not service
            ligne |= {"verdict": "serre" if serre else "attendu", "po": quand["po"],
                      "texte": ("Réservé " if service else "Arrive ") + jour(quand["date"]) + (f", {pluriel(ecart, 'jour')} avant" if serre else ""), "doc": quand["doc"], "extrait": quand["extrait"]}
        else:
            tard = [x for x in lots if x["date"] > limite]
            k = n - a_temps
            if s:
                h = next((x for x in reversed(s["historique"]) if x.get("ton") == "mal"), None) or (s["historique"][-1] if s["historique"] else {})
                src = s["blocage"] or h
                ligne |= {"verdict": "bloque" if s["statut"] != "silence" else "inconnu", "texte": s["raison"], "doc": src.get("doc"), "extrait": src.get("extrait")}
            elif service and lots:
                x = lots[-1]
                ligne |= {"verdict": "bloque", "po": x["po"], "texte": f"Réservé {jour(x['date'])}, pas {jour(b['date'])}", "doc": x["doc"], "extrait": x["extrait"]}
            elif tard:
                x = tard[-1]
                ligne |= {"verdict": "bloque", "po": x["po"], "texte": (f"Il en manque {k} : arrivée {jour(x['date'])}, trop tard" if n > 1 else f"Prévu {jour(x['date'])}, trop tard"), "doc": x["doc"], "extrait": x["extrait"]}
            elif pos and any(etats[p]["passee"] for p in pos):
                ligne |= {"verdict": "inconnu", "texte": "Commandé, pas encore de date"}
            else:
                ligne |= {"verdict": "inconnu", "texte": "Pas encore commandé"}
        lignes.append(ligne)
    v = {x["verdict"] for x in lignes}
    verdict = "pas_pret" if "bloque" in v else "a_surveiller" if v & {"inconnu", "serre"} else "pret" if v == {"la"} else "en_bonne_voie"
    ordre = {"bloque": 0, "inconnu": 1, "serre": 2, "attendu": 3, "la": 4}
    return {"id": b["id"], "verdict": verdict, "lignes": sorted(lignes, key=lambda x: ordre[x["verdict"]])}


def relances(besoins: list[dict], commandes: dict, etats: dict, articles: dict, verdicts: list[dict]) -> list[dict]:
    """Prépare les messages. Rien ne part tout seul."""
    out, vus = [], set()
    for b, v in zip(besoins, verdicts, strict=True):
        for x in v["lignes"]:
            if x["verdict"] not in ("bloque", "inconnu") or x["po"] in vus or not x["po"]:
                continue
            c, e = commandes[x["po"]], etats[x["po"]]
            if e["statut"] in ("a_venir", "attente") or (e["blocage"] and "douane" not in (e["blocage"]["note"] or "").lower()):
                continue
            vus.add(x["po"])
            art = articles[c["ref"]][0].lower() + articles[c["ref"]][1:]
            limite = ouvre_avant(b["date"])
            lim = jour(limite)
            tard = sum(lot["qte"] for lot in e["lots"] if lot["date"] > limite) or e["manque"]
            if e["blocage"]:
                corps = f"Bonjour,\n\nNotre commande {c['po']} ({c['ref']}, {art}) est bloquée. Motif donné par le transporteur : « {e['blocage']['note']} ». Pouvez-vous nous envoyer le document demandé aujourd'hui ? Nous le transmettrons au transporteur dès réception.\n\nNous avons besoin du matériel au plus tard {lim}."
            elif e["statut"] == "silence":
                corps = f"Bonjour,\n\nNous n'avons pas encore de date de livraison pour notre commande {c['po']} du {jour(c['passee'], False)} ({c['qte']} x {c['ref']}, {art}).\n\nPouvez-vous nous confirmer qu'elle sera chez nous au plus tard {lim} ?"
            elif not e["lots"]:
                corps = f"Bonjour,\n\nIl nous manque {e['manque']} x {c['ref']} ({art}) sur la commande {c['po']}, et nous n'avons plus de date. Nous en avons besoin au plus tard {lim}.\n\nQuand pouvez-vous nous les livrer ?"
            elif c["ref"].startswith("LOC"):
                corps = f"Bonjour,\n\nVotre rappel pour la réservation {c['po']} indique {jour(x_date(e))}. Notre réservation porte sur {jour(b['date'])}, comme vous l'aviez confirmé.\n\nPouvez-vous corriger et nous confirmer {jour(b['date'])} par écrit ?"
            else:
                corps = f"Bonjour,\n\nPour la commande {c['po']}, vous annoncez {tard} x {c['ref']} ({art}) pour {jour(x_date(e))}. Nous en avons besoin au plus tard {lim}.\n\nPouvez-vous avancer l'envoi, ou nous proposer une solution de dépannage ?"
            out.append({"po": c["po"], "a": c["contact"], "besoin": b["id"], "objet": f"Commande {c['po']} : {'date à corriger' if c['ref'].startswith('LOC') else 'livraison avant le ' + lim.split(' ', 1)[1]}",
                        "corps": corps + f"\n\nMerci d'avance,\n{c['demandeur']}"})
    return out


def ouvre_avant(iso):
    """Le dernier jour ouvré avant une date."""
    d = date.fromisoformat(iso) - timedelta(days=1)
    while d.weekday() > 4:
        d -= timedelta(days=1)
    return d.isoformat()


def x_date(e):
    return max(x["date"] for x in e["lots"])


def photo(commandes: dict, docs: list[dict], besoins: list[dict], articles: dict, au: str) -> dict:
    """L'état complet de l'entreprise à une date : c'est ce que rejoue la frise du site."""
    par_po = {p: [d for d in docs if d["po"] == p] for p in commandes}
    etats = {p: etat(c, par_po[p], au) for p, c in commandes.items()}
    v = [besoin(b, commandes, etats, au) for b in besoins]
    return {"date": au, "etats": etats, "besoins": v, "relances": relances(besoins, commandes, etats, articles, v)}
