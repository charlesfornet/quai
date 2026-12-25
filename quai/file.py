"""La file de validation, tenue dans les tickets (Issues) du dépôt GitHub.

- Relance à envoyer : un ticket par message. On corrige le texte si besoin, on pose l'étiquette « envoyer », Quai envoie et ferme.
- Document à trier : un ticket avec les commandes possibles. Le propriétaire répond « PO-110 », Quai le range.
Seules les personnes ayant des droits sur le dépôt peuvent poser une étiquette, et seule la réponse du propriétaire compte.
"""
from __future__ import annotations

import os
import re

import requests

DEBUT, FIN = "<!-- message -->", "<!-- fin -->"


class Tickets:
    def __init__(self, depot=None, jeton=None):
        self.depot, self.jeton = depot or os.environ.get("GITHUB_REPOSITORY"), jeton or os.environ.get("GITHUB_TOKEN")
        self.proprietaire = (self.depot or "/").split("/")[0]

    @property
    def actif(self):
        return bool(self.depot and self.jeton)

    def _api(self, methode, chemin, **k):
        r = requests.request(methode, f"https://api.github.com/repos/{self.depot}/{chemin}", timeout=30,
                             headers={"authorization": f"Bearer {self.jeton}", "accept": "application/vnd.github+json"}, **k)
        r.raise_for_status()
        return r.json() if r.content else None

    def ouverts(self, etiquette):
        return [i for i in self._api("GET", "issues", params={"state": "open", "labels": etiquette, "per_page": 100}) if "pull_request" not in i]

    def creer(self, titre, corps, etiquettes):
        return self._api("POST", "issues", json={"title": titre, "body": corps, "labels": etiquettes})["number"]

    def preparer(self):
        """L'étiquette « envoyer » doit exister pour qu'on puisse la poser."""
        try:
            self._api("POST", "labels", json={"name": "envoyer", "color": "19704a", "description": "Relu et validé : Quai peut envoyer"})
        except requests.HTTPError as e:
            if e.response.status_code != 422:  # 422 : elle existe déjà
                raise

    def modifier(self, n, corps):
        self._api("PATCH", f"issues/{n}", json={"body": corps})

    def commenter(self, n, texte):
        self._api("POST", f"issues/{n}/comments", json={"body": texte})

    def fermer(self, n):
        self._api("PATCH", f"issues/{n}", json={"state": "closed"})

    def reponses(self, n):
        return [c["body"] for c in self._api("GET", f"issues/{n}/comments", params={"per_page": 100}) if c["user"]["login"].lower() == self.proprietaire.lower()]


def corps_relance(r):
    return (f"**À :** {r['a']}\n**Objet :** {r['objet']}\n\nCorrige le texte si besoin, puis pose l'étiquette `envoyer`. Pour abandonner, ferme le ticket.\n\n"
            f"{DEBUT}\n{r['corps']}\n{FIN}\n")


def message(corps):
    m = re.search(re.escape(DEBUT) + r"\s*(.*?)\s*" + re.escape(FIN), corps.replace("\r", ""), re.S)
    return m[1] if m and m[1] else None


def traiter_relances(t, etat, relances, commandes, envoyer):
    """Envoie ce qui a été validé, puis ouvre ou met à jour les tickets restants."""
    faits, suivis = [], etat.setdefault("relances", {})
    ouverts = {i["number"]: i for i in t.ouverts("relance")}
    for po, s in suivis.items():
        i = ouverts.get(s["ticket"])
        if not i or "envoyer" not in {x["name"] for x in i["labels"]} or s.get("envoyee"):
            continue
        texte = message(i["body"] or "")
        if not texte:
            t.commenter(i["number"], "Je ne retrouve plus le message dans ce ticket. Remets le texte entre les deux repères, puis repose l'étiquette.")
            continue
        s["envoyee"] = True  # noté avant l'envoi : mieux vaut un message pas parti, visible ici, que deux fois le même
        try:
            reel = envoyer(commandes[po]["contact"], s["objet"], texte)
        except Exception as e:  # noqa: BLE001
            s["envoyee"] = False
            t.commenter(i["number"], f"L'envoi a échoué ({type(e).__name__}). Je réessaierai au prochain passage.")
            continue
        t.commenter(i["number"], f"Envoyé à {commandes[po]['contact']}." if reel == commandes[po]["contact"] else "Envoyé. Ce fournisseur est fictif : le message est arrivé dans la boîte de démo.")
        t.fermer(i["number"])
        ouverts.pop(i["number"])
        faits.append(po)
    voulues = {r["po"]: r for r in relances}
    for po, r in voulues.items():
        s, corps = suivis.get(po), corps_relance(r)
        if s and s["corps"] == corps:
            continue
        i = ouverts.get(s["ticket"]) if s else None
        if i:
            if (i["body"] or "").replace("\r", "").strip() == s["corps"].strip():  # pas touché par une personne : on peut le mettre à jour
                t.modifier(i["number"], corps)
                s |= {"corps": corps, "objet": r["objet"]}
        else:
            suivis[po] = {"ticket": t.creer(f"Relance {po} : {r['objet'].split(' : ', 1)[-1]}", corps, ["relance"]), "corps": corps, "objet": r["objet"]}
    for po, s in suivis.items():
        if po not in voulues and s["ticket"] in ouverts:
            t.commenter(s["ticket"], "Plus nécessaire : la commande est débloquée.")
            t.fermer(s["ticket"])
    return faits


def traiter_tri(t, etat, commandes):
    """Rend les choix faits par le propriétaire : {clé du document: PO}. Le texte du mail n'est jamais recopié dans le ticket."""
    choix = {}
    for d in etat["a_trier"]:
        if not d.get("ticket"):
            liste = "\n".join(f"- {p} : {commandes[p]['ref']}, {commandes[p]['fournisseur']}" for p in d["candidats"]) or "- aucune piste"
            d["ticket"] = t.creer(f"À trier : document {d['cle']}", f"Je ne sais pas de quelle commande parle ce document ({d['pourquoi']}).\n\n{liste}\n\nRéponds avec le numéro, par exemple `PO-110`, ou `ignorer`.", ["a-trier"])
            continue
        for r in reversed(t.reponses(d["ticket"])):
            m = re.search(r"PO-\d{3}", r.upper())
            if (m and m[0] in commandes) or "ignorer" in r.lower():
                choix[d["cle"]] = m[0] if m and m[0] in commandes else "ignorer"
                t.commenter(d["ticket"], "Rangé." if m else "Ignoré.")
                t.fermer(d["ticket"])
                break
    return choix
