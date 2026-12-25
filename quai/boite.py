"""La boîte mail : relève les nouveaux messages par IMAP, et envoie une relance validée par SMTP.

Variables : QUAI_ADRESSE, QUAI_MOT_DE_PASSE (mot de passe d'application). Sans elles, on lit le dossier « entrants/ ».

Quai ne lit que les messages écrits à l'adresse suivie de « +quai » (nom+quai@gmail.com). Tout le reste de la boîte
est ignoré : ces messages ne sont même pas téléchargés. On peut donc le brancher sur une boîte qui sert à autre chose.
"""
from __future__ import annotations

import hashlib
import imaplib
import os
import re
import smtplib
import subprocess
from datetime import date, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import getaddresses, parseaddr, parsedate_to_datetime

from quai.corpus import RACINE

MAX_PAR_PASSE, MAX_TEXTE, MAX_PDF = 20, 6000, 2_000_000
JOURS = 7
ENTRANTS = RACINE / "entrants"


def adresse():
    return os.environ.get("QUAI_ADRESSE") or None


def alias(a=None):
    """nom@gmail.com devient nom+quai@gmail.com : la seule adresse que Quai écoute et montre."""
    a = a or adresse()
    if not a:
        return None
    nom, dom = a.strip().lower().rsplit("@", 1)
    return f"{nom.split('+')[0]}+quai@{dom}"


def pour_quai(m, cible) -> bool:
    champs = [str(v) for c in ("To", "Cc", "Delivered-To", "X-Original-To") for v in m.get_all(c, [])]
    return cible in {a.lower() for _, a in getaddresses(champs)}


def _pdf(octets: bytes) -> str:
    try:
        r = subprocess.run(["pdftotext", "-layout", "-l", "5", "-", "-"], input=octets, capture_output=True, timeout=20)
        return r.stdout.decode("utf-8", "replace").strip()
    except (subprocess.TimeoutExpired, OSError):
        return ""


def _html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", s)
    import html
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def sans_citation(t: str) -> str:
    """Coupe l'ancien message recopié sous une réponse : ses vieilles dates ne doivent pas être relues."""
    m = re.search(r"(?m)^(>|Le .{5,120} a écrit\s*:|On .{5,120} wrote:|-{2,} ?(Message d'origine|Original Message))", t)
    return (t[:m.start()] if m and m.start() > 10 else t).strip()


def convertir(octets: bytes, moi: str | None = None) -> dict | None:
    """Un message brut devient un document, ou None s'il faut l'ignorer (nous-mêmes, robots, listes)."""
    m = message_from_bytes(octets, policy=policy.default)
    nom, de = parseaddr(str(m.get("From", "")))
    if moi and (de.lower() in (moi.lower(), alias(moi)) or not pour_quai(m, alias(moi))):
        return None
    if str(m.get("Auto-Submitted", "no")).lower() != "no" or m.get("List-Unsubscribe") or str(m.get("Precedence", "")).lower() in ("bulk", "list", "junk"):
        return None
    if re.search(r"no-?reply|mailer-daemon|postmaster", de, re.I):
        return None
    corps = m.get_body(preferencelist=("plain", "html"))
    texte = ""
    if corps is not None:
        try:
            texte = corps.get_content()
        except (LookupError, UnicodeError):
            texte = (corps.get_payload(decode=True) or b"").decode("utf-8", "replace")
        if corps.get_content_type() == "text/html":
            texte = _html(texte)
    texte = sans_citation(texte.replace("\r", ""))
    pieces = [p for p in m.iter_attachments() if p.get_content_type() == "application/pdf" or str(p.get_filename() or "").lower().endswith(".pdf")]
    for p in pieces[:3]:
        o = p.get_payload(decode=True) or b""
        if o and len(o) <= MAX_PDF:
            texte += "\n\n" + _pdf(o)
    texte = re.sub(r"[ \t]{3,}", "    ", re.sub(r"\n{3,}", "\n\n", texte)).strip()[:MAX_TEXTE]
    if not texte:
        return None
    cle = str(m.get("Message-ID") or "") or hashlib.sha256(octets).hexdigest()
    try:
        recu = parsedate_to_datetime(str(m.get("Date"))).isoformat()
    except (TypeError, ValueError):
        recu = None
    return {"cle": hashlib.sha256(cle.encode()).hexdigest()[:12], "de": de.lower(), "nom": nom, "objet": re.sub(r"\s+", " ", str(m.get("Subject") or "Sans objet"))[:140], "texte": texte, "recu": recu}


def relever(vus: set[str], connexion=None) -> list[dict]:
    """Les messages des 7 derniers jours qu'on n'a pas encore lus. La boîte reste la source : si la mémoire est perdue, on la relit."""
    moi, passe = adresse(), os.environ.get("QUAI_MOT_DE_PASSE")
    if connexion is not None and not moi:
        raise RuntimeError("QUAI_ADRESSE manquante : sans elle, impossible de savoir quels messages sont pour Quai")
    bruts = []
    if connexion is None and not (moi and passe):
        bruts = [p.read_bytes() for p in sorted(ENTRANTS.glob("*.eml"))] if ENTRANTS.exists() else []
    else:
        c = connexion or imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
        try:
            if connexion is None:
                c.login(moi, passe.replace(" ", ""))
            c.select("INBOX", readonly=True)
            depuis = date.today() - timedelta(days=JOURS)
            mois = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[depuis.month - 1]
            _, r = c.uid("search", None, f'(SINCE {depuis.day:02d}-{mois}-{depuis.year} TO "{alias(moi)}")')
            for uid in r[0].split()[-200:]:
                _, taille = c.uid("fetch", uid, "(RFC822.SIZE)")
                n = re.search(rb"RFC822\.SIZE (\d+)", b" ".join(x if isinstance(x, bytes) else x[0] for x in taille if x))
                if n and int(n[1]) > 8_000_000:
                    continue
                _, x = c.uid("fetch", uid, "(BODY.PEEK[])")
                bruts.append(next(y[1] for y in x if isinstance(y, tuple)))
        finally:
            c.logout()
    out, deja = [], set(vus)
    for b in bruts:
        d = convertir(b, moi)
        if d and d["cle"] not in deja:
            deja.add(d["cle"])
            out.append(d)
    return out[:MAX_PAR_PASSE]


def envoyer(a: str, objet: str, corps: str, smtp=None) -> str:
    """N'est appelé qu'après validation humaine. Les fournisseurs fictifs (.example) n'existent pas : le message va dans notre propre boîte."""
    moi = adresse()
    reel = moi if a.endswith(".example") else a
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = moi, reel, objet if reel == a else f"[pour {a}] {objet}"
    m.set_content(corps)
    s = smtp or smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
    try:
        if smtp is None:
            s.login(moi, os.environ["QUAI_MOT_DE_PASSE"].replace(" ", ""))
        s.send_message(m)
    finally:
        s.quit()
    return reel
