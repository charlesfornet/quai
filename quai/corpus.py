"""Écrit les documents sur le disque dans leur vrai format : .eml, .pdf et .json. Le lecteur repart de ces fichiers."""
from __future__ import annotations

import json
import shutil
import subprocess
from email import message_from_bytes, policy
from email.message import EmailMessage
from pathlib import Path

from quai.scenarios import documents

RACINE = Path(__file__).resolve().parent.parent
BOITE = RACINE / "docs" / "boite"


def ecrire():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    pdfmetrics.registerFont(TTFont("D", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    shutil.rmtree(BOITE, ignore_errors=True)
    BOITE.mkdir(parents=True)
    for d in documents():
        p = BOITE / d["id"]
        if d["canal"] == "mail":
            m = EmailMessage()
            m["From"], m["To"], m["Subject"], m["Date"] = d["de"], "achats@mareo.example", d["objet"], d["date"] + " 09:00"
            m.set_content(d["texte"])
            p.with_suffix(".eml").write_bytes(m.as_bytes())
        elif d["canal"] == "pdf":
            c = canvas.Canvas(str(p.with_suffix(".pdf")), invariant=1)
            c.setFont("D", 11)
            y = 780
            for ligne in d["texte"].split("\n"):
                c.drawString(60, y, ligne)
                y -= 20
            c.setTitle(d["objet"])
            c.save()
        else:
            p.with_suffix(".json").write_text(json.dumps({k: d[k] for k in ("canal", "date", "de", "objet", "texte")}, ensure_ascii=False, indent=1), "utf-8")


def lire() -> list[dict]:
    """Relit les fichiers bruts, sans rien connaître des réponses attendues."""
    attendu = {d["id"]: d for d in documents()}
    out = []
    for p in sorted(BOITE.iterdir()):
        base = {"id": p.stem, "date": attendu[p.stem]["date"], "genre": attendu[p.stem]["genre"]}
        if p.suffix == ".eml":
            m = message_from_bytes(p.read_bytes(), policy=policy.default)
            base |= {"canal": "mail", "de": m["From"], "objet": m["Subject"], "texte": m.get_content().strip()}
        elif p.suffix == ".pdf":
            t = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout
            base |= {"canal": "pdf", "de": attendu[p.stem]["de"], "objet": attendu[p.stem]["objet"], "texte": t.strip()}
        else:
            base |= json.loads(p.read_text("utf-8"))
        out.append(base)
    return out


if __name__ == "__main__":
    ecrire()
    print(len(list(BOITE.iterdir())), "documents écrits")
