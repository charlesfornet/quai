"""L'entreprise fictive : 24 commandes, leurs documents, et pour chaque document ce qu'un bon lecteur doit y trouver.

Maréo Robotics, ses fournisseurs et ses salariés n'existent pas. Les textes sont écrits à la main,
avec les pièges d'une vraie boîte mail : dates contradictoires, livraisons partielles, références remplacées,
délais donnés en toutes lettres, doublons de facture, faux changement de RIB.
"""
from __future__ import annotations

AUJOURDHUI = "2027-03-09"
DEBUT = "2027-02-15"

ARTICLES = {
    "BAT-48": "Batterie lithium 48 V", "CNX-8M": "Connecteur étanche 8 broches", "ORG-70": "Joint torique 70 mm",
    "ANT-IR": "Antenne satellite", "HYD-2": "Hydrophone", "BAL-1": "Balise de repérage", "GIL-50": "Gilet de flottaison",
    "LOC-BAT": "Location du bateau d'essai", "SAN-4": "Sangle d'arrimage 4 m", "CAI-120": "Caisse de transport",
    "OMB-50": "Câble ombilical 50 m", "PC-14": "Ordinateur portable", "ECR-27": "Écran 27 pouces", "BUR-140": "Bureau 140 cm",
    "CAS-1": "Casque audio", "BAD-1": "Badge d'accès", "COQ-A": "Coque composite", "MOT-90": "Moteur 90 W",
    "PCB-NAV": "Carte de navigation", "HEL-3": "Hélice 3 pales", "SUP-7": "Support mécanique", "RES-5": "Résine époxy 5 kg",
    "OUT-22": "Coffret d'outillage",
}

BESOINS = [
    {"id": "essai", "titre": "Essai en mer", "date": "2027-03-18", "lieu": "Au large de Lorient", "marge": 1,
     "lignes": {"BAT-48": 6, "CNX-8M": 12, "ORG-70": 40, "ANT-IR": 2, "HYD-2": 4, "BAL-1": 2, "GIL-50": 5,
                "LOC-BAT": 1, "SAN-4": 8, "CAI-120": 2, "OMB-50": 1}},
    {"id": "arrivees", "titre": "Trois nouveaux arrivent", "date": "2027-03-15", "lieu": "Bureau de Paris", "marge": 0,
     "lignes": {"PC-14": 3, "ECR-27": 3, "BUR-140": 3, "CAS-1": 3, "BAD-1": 3}},
    {"id": "serie", "titre": "Série pilote de 10 drones", "date": "2027-03-29", "lieu": "Atelier de Lorient", "marge": 1,
     "lignes": {"COQ-A": 10, "MOT-90": 10, "PCB-NAV": 10, "HEL-3": 10, "SUP-7": 10, "RES-5": 5}},
]


def f(type_, extrait, ref=None, qte=None, date=None, montant=None, note=None):
    """Un fait : ce que le document affirme, avec le passage exact qui le prouve."""
    return {"type": type_, "ref": ref, "qte": qte, "date": date, "montant": montant, "note": note, "extrait": extrait}


def fr(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def eur(x):
    return f"{x:,.2f} €".replace(",", " ").replace(".", ",")


CO = {}


def commande(po, fournisseur, contact, demandeur, ref, qte, pu, passee, docs):
    CO[po] = {"po": po, "fournisseur": fournisseur, "contact": contact, "demandeur": demandeur, "ref": ref, "qte": qte,
              "pu": pu, "passee": passee, "docs": docs}


def bc(d, po, four, ref, qte, pu, voulu):
    t = (f"MARÉO ROBOTICS\nBon de commande {po}\nDate : {fr(d)}\nFournisseur : {four}\n\n"
         f"Référence    Désignation    Quantité    Prix unitaire\n{ref}    {ARTICLES[ref]}    {qte}    {eur(pu)}\n\n"
         f"Total HT : {eur(pu * qte)}\nLivraison souhaitée : {fr(voulu)}\n")
    return {"date": d, "canal": "pdf", "genre": "Bon de commande", "de": "Maréo Robotics", "objet": f"Bon de commande {po}", "texte": t,
            "faits": [f("commande", f"{ref}    {ARTICLES[ref]}    {qte}", ref, qte, montant=pu * qte)]}


def facture(d, po, four, num, ref, qte, montant, livraison=None, faits=None):
    t = (f"{four}\nFacture n° {num}\nDate : {fr(d)}\nVotre commande : {po}\n\n{ref}    {ARTICLES[ref]}    {qte}\n\n"
         f"Total HT : {eur(montant)}\n" + (f"Date de livraison : {fr(livraison)}\n" if livraison else "") + "Paiement à 30 jours\n")
    x = [f("facture", f"Total HT : {eur(montant)}", ref, qte, montant=montant, note=num)]
    if livraison:
        x.append(f("date_prevue", f"Date de livraison : {fr(livraison)}", ref, date=livraison))
    return {"date": d, "canal": "pdf", "genre": "Facture", "de": four, "objet": f"Facture {num}", "texte": t, "faits": faits or x}


def bl(d, po, four, ref, qte, sur=None):
    t = (f"{four}\nBon de livraison\nDate : {fr(d)}\nCommande : {po}\n\n{ref}    {ARTICLES[ref]}\n"
         f"Quantité livrée : {qte}" + (f" sur {sur}" if sur else "") + "\nReçu en bon état. Signature : M. Kermorvan\n")
    return {"date": d, "canal": "pdf", "genre": "Bon de livraison", "de": four, "objet": f"Bon de livraison {po}", "texte": t,
            "faits": [f("reception", f"Quantité livrée : {qte}", ref, qte, date=d)]}


def mail(d, de, objet, texte, *faits):
    return {"date": d, "canal": "mail", "genre": "Mail", "de": de, "objet": objet, "texte": texte, "faits": list(faits)}


def msg(d, de, texte, *faits):
    return {"date": d, "canal": "message", "genre": "Message d'équipe", "de": de, "objet": "#achats", "texte": texte, "faits": list(faits)}


def colis(d, po, num, texte, *faits):
    return {"date": d, "canal": "colis", "genre": "Suivi de colis", "de": "Transporteur", "objet": f"Colis {num}",
            "texte": f"Colis {num} (réf. client {po})\n{texte}", "faits": list(faits)}


# --- Essai en mer ---------------------------------------------------------------------------------------------
P, S, C = "PO-101", "Voltamer", "commandes@voltamer.example"
commande(P, S, C, "Inès", "BAT-48", 6, 890, "2027-02-16", [
    bc("2027-02-16", P, S, "BAT-48", 6, 890, "2027-03-12"),
    mail("2027-02-17", C, f"Votre commande {P}", "Bonjour,\n\nNous confirmons la commande de 6 batteries BAT-48. Livraison prévue le 12 mars.\n\nCordialement,\nService commandes",
         f("date_prevue", "Livraison prévue le 12 mars", "BAT-48", date="2027-03-12")),
    facture("2027-03-02", P, S, "V-2210", "BAT-48", 6, 5340, "2027-03-12"),
    bl("2027-03-05", P, S, "BAT-48", 4, 6),
    msg("2027-03-05", "Malo", "4 batteries reçues ce matin pour la PO-101, il en manque 2. Je les mets en charge."),
    mail("2027-03-08", C, f"Re: Votre commande {P}", "Bonjour Inès,\n\nPetit point sur le reliquat : nous avons eu un souci de cellules chez notre fabricant. Les deux dernières ne partiront pas le 12 comme prévu, comptez plutôt le 19.\n\nToutes nos excuses,\nService commandes",
         f("date_prevue", "comptez plutôt le 19", "BAT-48", 2, date="2027-03-19")),
])
P, S, C = "PO-102", "Connectique Atlantique", "adv@connectique-atlantique.example"
commande(P, S, C, "Inès", "CNX-8M", 12, 46, "2027-02-16", [
    bc("2027-02-16", P, S, "CNX-8M", 12, 46, "2027-03-05"),
    mail("2027-02-18", C, f"{P} : référence arrêtée", "Bonjour,\n\nLa référence CNX-8M n'est plus fabriquée. Nous vous proposons la CNX-8M-B, même filetage et même étanchéité, au même prix. Sans retour de votre part nous restons en attente.\n\nBien à vous",
         f("remplacement", "Nous vous proposons la CNX-8M-B", "CNX-8M", note="CNX-8M-B"), f("blocage", "Sans retour de votre part nous restons en attente", "CNX-8M", note="Accord attendu sur la référence de remplacement")),
    msg("2027-02-19", "Malo", "Vu avec la méca pour la PO-102 : la CNX-8M-B convient, tu peux valider.",
        f("deblocage", "la CNX-8M-B convient, tu peux valider", "CNX-8M")),
    mail("2027-02-22", C, f"Re: {P}", "Merci pour votre accord. Les 12 connecteurs CNX-8M-B partent demain, vous les aurez le 26 février.",
         f("date_prevue", "vous les aurez le 26 février", "CNX-8M", 12, date="2027-02-26")),
    bl("2027-02-26", P, S, "CNX-8M", 12),
    facture("2027-02-26", P, S, "CA-0871", "CNX-8M", 12, 552),
])
P, S, C = "PO-103", "Nordic Seals AB", "orders@nordicseals.example"
commande(P, S, C, "Malo", "ORG-70", 100, 1.8, "2027-02-17", [
    bc("2027-02-17", P, S, "ORG-70", 100, 1.8, "2027-03-01"),
    mail("2027-02-18", C, f"Order {P}", "Hello,\n\nThank you for your order. 100 pcs ORG-70 will ship this week, delivery expected on 25 February.\n\nBest regards,\nNordic Seals",
         f("date_prevue", "delivery expected on 25 February", "ORG-70", 100, date="2027-02-25")),
    colis("2027-02-25", P, "NS4471", "Livré le 25/02/2027 à 10 h 12, signé KERMORVAN. 1 colis sur 1. Contenu : ORG-70 x 100",
          f("reception", "Contenu : ORG-70 x 100", "ORG-70", 100, date="2027-02-25")),
    facture("2027-02-26", P, S, "NS-3302", "ORG-70", 100, 180),
])
P, S, C = "PO-104", "SatLink Components", "sales@satlink-components.example"
commande(P, S, C, "Inès", "ANT-IR", 2, 640, "2027-02-18", [
    bc("2027-02-18", P, S, "ANT-IR", 2, 640, "2027-03-10"),
    mail("2027-02-19", C, f"{P} confirmed", "Hi Inès,\n\nOrder confirmed, 2 x ANT-IR. Estimated arrival March 8.\n\nThanks,\nDana",
         f("date_prevue", "Estimated arrival March 8", "ANT-IR", 2, date="2027-03-08")),
    colis("2027-03-01", P, "SL9920", "Pris en charge à l'export. Livraison estimée : 08/03/2027",
          f("date_prevue", "Livraison estimée : 08/03/2027", "ANT-IR", date="2027-03-08")),
    colis("2027-03-04", P, "SL9920", "Colis retenu en douane. Document manquant : facture pro forma. Livraison suspendue jusqu'à réception du document.",
          f("blocage", "Colis retenu en douane", "ANT-IR", note="Retenu en douane : il manque la facture pro forma")),
])
P, S, C = "PO-105", "Hydrosens", "support@hydrosens.example"
commande(P, S, C, "Malo", "HYD-2", 4, 1150, "2027-02-16", [
    bc("2027-02-16", P, S, "HYD-2", 4, 1150, "2027-03-05"),
    mail("2027-02-17", C, f"Commande {P}", "Bonjour,\n\nCommande bien enregistrée. Vos 4 hydrophones seront livrés le 3 mars.\n\nHydrosens",
         f("date_prevue", "seront livrés le 3 mars", "HYD-2", 4, date="2027-03-03")),
    bl("2027-03-03", P, S, "HYD-2", 4),
    msg("2027-03-04", "Malo", "PO-105 : sur les 4 hydrophones, un est mort. Il a pris l'eau au test en bassin. Je le renvoie.",
        f("defaut", "un est mort", "HYD-2", 1)),
    mail("2027-03-05", C, f"Retour {P}", "Bonjour Malo,\n\nBien reçu pour l'hydrophone défectueux, il est sous garantie. Le remplaçant sera chez vous mardi 16.\n\nBonne journée",
         f("date_prevue", "Le remplaçant sera chez vous mardi 16", "HYD-2", 1, date="2027-03-16")),
    facture("2027-03-05", P, S, "HS-1190", "HYD-2", 4, 4600),
])
P, S, C = "PO-106", "Balisea", "contact@balisea.example"
commande(P, S, C, "Inès", "BAL-1", 2, 310, "2027-02-22", [
    bc("2027-02-22", P, S, "BAL-1", 2, 310, "2027-03-12"),
    mail("2027-02-22", "ines@mareo.example", f"Commande {P}", "Bonjour,\n\nVous trouverez ci-joint notre commande de 2 balises BAL-1. Merci de nous confirmer la date de livraison.\n\nInès"),
    mail("2027-02-23", C, "Réponse automatique", f"Bonjour,\n\nNous avons bien reçu votre message ({P}). Notre équipe est en salon et vous répondra dès que possible."),
])
P, S, C = "PO-107", "Sécurimer", "commandes@securimer.example"
commande(P, S, C, "Malo", "GIL-50", 5, 78, "2027-02-22", [
    bc("2027-02-22", P, S, "GIL-50", 5, 78, "2027-03-08"),
    mail("2027-02-23", C, f"Confirmation {P}", "Bonjour, vos 5 gilets GIL-50 sont en stock. Livraison le 2 mars.",
         f("date_prevue", "Livraison le 2 mars", "GIL-50", 5, date="2027-03-02")),
    colis("2027-03-02", P, "SM2204", "Livré le 02/03/2027 à 16 h 40, déposé à l'accueil. Contenu : GIL-50 x 5",
          f("reception", "Contenu : GIL-50 x 5", "GIL-50", 5, date="2027-03-02")),
    msg("2027-03-03", "Yann", "Quelqu'un a vu les gilets de la PO-107 ? Le transporteur dit livré mais je ne les ai pas."),
    msg("2027-03-03", "Malo", "Trouvés, ils étaient au local vélo. Les 5 y sont."),
    facture("2027-03-03", P, S, "SE-771", "GIL-50", 5, 390),
])
P, S, C = "PO-108", "LogiMer", "reservation@logimer.example"
commande(P, S, C, "Yann", "LOC-BAT", 1, 2400, "2027-02-19", [
    bc("2027-02-19", P, S, "LOC-BAT", 1, 2400, "2027-03-18"),
    mail("2027-02-22", C, f"Réservation {P}", "Bonjour Yann,\n\nLe bateau est réservé pour vous le 18 mars à la journée, avec skipper.\n\nLogiMer",
         f("date_prevue", "réservé pour vous le 18 mars", "LOC-BAT", 1, date="2027-03-18")),
    mail("2027-03-08", C, f"Rappel de votre réservation {P}", "Bonjour,\n\nRappel : nous vous attendons le vendredi 19 mars à 7 h au ponton B, comme convenu. Pensez au gasoil.\n\nLogiMer",
         f("date_prevue", "nous vous attendons le vendredi 19 mars", "LOC-BAT", 1, date="2027-03-19")),
])
P, S, C = "PO-109", "Accastillage du Port", "vente@accastillage-du-port.example"
commande(P, S, C, "Yann", "SAN-4", 8, 14.5, "2027-02-24", [
    bc("2027-02-24", P, S, "SAN-4", 8, 14.5, "2027-03-10"),
    bl("2027-02-26", P, S, "SAN-4", 8),
    facture("2027-02-26", P, S, "AP-118", "SAN-4", 8, 116),
])
P, S, C = "PO-123", "Caissor", "adv@caissor.example"
commande(P, S, C, "Yann", "CAI-120", 2, 265, "2027-02-25", [
    bc("2027-02-25", P, S, "CAI-120", 2, 265, "2027-03-12"),
    mail("2027-02-26", C, f"Votre commande {P}", "Bonjour, commande enregistrée. Expédition des 2 caisses sous une dizaine de jours."),
    mail("2027-03-08", C, f"Re: {P}", "Bonjour Yann, c'est parti ce matin, vous les aurez jeudi.",
         f("date_prevue", "vous les aurez jeudi", "CAI-120", 2, date="2027-03-11")),
])
P, S, C = "PO-124", "Câbles Océan", "suivi@cables-ocean.example"
commande(P, S, C, "Malo", "OMB-50", 1, 1980, "2027-02-18", [
    bc("2027-02-18", P, S, "OMB-50", 1, 1980, "2027-03-10"),
    mail("2027-02-19", C, f"Accusé {P}", "Bonjour,\n\nFabrication de votre câble OMB-50 lancée. Nous visons une livraison le 10 mars.\n\nCordialement",
         f("date_prevue", "une livraison le 10 mars", "OMB-50", 1, date="2027-03-10")),
    colis("2027-03-08", P, "CO5518", "En transit. Livraison estimée : 10/03/2027", f("date_prevue", "Livraison estimée : 10/03/2027", "OMB-50", date="2027-03-10")),
    colis("2027-03-09", P, "CO5518", "Incident de tri. Nouvelle livraison estimée : 12/03/2027", f("date_prevue", "Nouvelle livraison estimée : 12/03/2027", "OMB-50", date="2027-03-12")),
])
# --- Trois arrivées -------------------------------------------------------------------------------------------
P, S, C = "PO-110", "BureauTech", "pro@bureautech.example"
commande(P, S, C, "Léa", "PC-14", 3, 1390, "2027-02-24", [
    bc("2027-02-24", P, S, "PC-14", 3, 1390, "2027-03-11"),
    mail("2027-02-25", C, f"Commande {P} confirmée", "Bonjour,\n\nMerci pour votre commande de 3 ordinateurs PC-14. Livraison le 10 mars.\n\nBureauTech Pro",
         f("date_prevue", "Livraison le 10 mars", "PC-14", 3, date="2027-03-10")),
    facture("2027-03-01", P, S, "BT-90412", "PC-14", 3, 4170, "2027-03-10"),
    mail("2027-03-08", C, f"Commande {P} : envoi en deux colis", "Bonjour,\n\nPour ne pas vous faire attendre, nous expédions en deux fois : 2 ordinateurs arrivent bien le 10 mars, le troisième suivra le 17.\n\nBureauTech Pro",
         f("date_prevue", "2 ordinateurs arrivent bien le 10 mars", "PC-14", 2, date="2027-03-10"),
         f("date_prevue", "le troisième suivra le 17", "PC-14", 1, date="2027-03-17")),
])
P, S, C = "PO-111", "BureauTech", "pro@bureautech.example"
commande(P, S, C, "Léa", "ECR-27", 3, 249, "2027-02-24", [
    bc("2027-02-24", P, S, "ECR-27", 3, 249, "2027-03-11"),
    mail("2027-02-25", C, f"Commande {P} confirmée", "Bonjour,\n\nVos 3 écrans ECR-27 seront livrés le 3 mars.\n\nBureauTech Pro",
         f("date_prevue", "seront livrés le 3 mars", "ECR-27", 3, date="2027-03-03")),
    colis("2027-03-03", P, "BT7781", "Livré le 03/03/2027 à 11 h 05, signé LEA M. Contenu : ECR-27 x 3",
          f("reception", "Contenu : ECR-27 x 3", "ECR-27", 3, date="2027-03-03")),
    facture("2027-03-03", P, S, "BT-90433", "ECR-27", 3, 747),
])
P, S, C = "PO-112", "Mobilier Net", "client@mobiliernet.example"
commande(P, S, C, "Léa", "BUR-140", 3, 219, "2027-02-25", [
    bc("2027-02-25", P, S, "BUR-140", 3, 219, "2027-03-12"),
    mail("2027-02-26", C, f"{P}", "Bonjour Léa, vos 3 bureaux arrivent vendredi 12 mars entre 8 h et 12 h. Le livreur ne monte pas les étages.",
         f("date_prevue", "arrivent vendredi 12 mars", "BUR-140", 3, date="2027-03-12")),
    facture("2027-03-04", P, S, "MN-5520", "BUR-140", 3, 657, "2027-03-12"),
])
P, S, C = "PO-113", "Achat par carte", "lea@mareo.example"
commande(P, S, C, "Léa", "CAS-1", 3, 89, "2027-03-02", [
    msg("2027-03-02", "Léa", "J'ai pris 3 casques CAS-1 en magasin sur ma carte pour les nouveaux (267 €), je les ai avec moi. Je note ça en PO-113.",
        f("commande", "J'ai pris 3 casques CAS-1", "CAS-1", 3, montant=267), f("reception", "je les ai avec moi", "CAS-1", 3, date="2027-03-02")),
])
P, S, C = "PO-114", "Accès Services", "badges@acces-services.example"
commande(P, S, C, "Léa", "BAD-1", 3, 12, "2027-02-26", [
    bc("2027-02-26", P, S, "BAD-1", 3, 12, "2027-03-12"),
    mail("2027-03-01", C, f"Badges {P}", "Bonjour, vos 3 badges BAD-1 sont encodés. Vous les recevrez le 4 mars par courrier suivi.",
         f("date_prevue", "Vous les recevrez le 4 mars", "BAD-1", 3, date="2027-03-04")),
    bl("2027-03-04", P, S, "BAD-1", 3),
])
# --- Série pilote ---------------------------------------------------------------------------------------------
P, S, C = "PO-115", "Tessel Carbone", "projets@tessel-carbone.example"
commande(P, S, C, "Inès", "COQ-A", 10, 720, "2027-02-17", [
    bc("2027-02-17", P, S, "COQ-A", 10, 720, "2027-03-24"),
    mail("2027-02-19", C, f"Lancement {P}", "Bonjour Inès,\n\nMoule prêt, on lance les 10 coques COQ-A lundi. Livraison le 24 mars.\n\nTessel",
         f("date_prevue", "Livraison le 24 mars", "COQ-A", 10, date="2027-03-24")),
    facture("2027-03-08", P, S, "TC-0319", "COQ-A", 10, 7776, "2027-03-24"),
])
P, S, C = "PO-116", "Brightspin Motors", "export@brightspin.example"
commande(P, S, C, "Inès", "MOT-90", 10, 135, "2027-02-15", [
    bc("2027-02-15", P, S, "MOT-90", 10, 135, "2027-03-22"),
    mail("2027-02-16", C, f"{P} order confirmation", "Dear Ines,\n\nWe confirm 10 pcs MOT-90. Delivery to your workshop on March 22.\n\nKind regards,\nBrightspin export team",
         f("date_prevue", "Delivery to your workshop on March 22", "MOT-90", 10, date="2027-03-22")),
    mail("2027-03-05", C, f"{P} schedule update", "Dear Ines,\n\nDue to backlog after the holiday, your motors will leave the factory on March 20 and not on March 12. Please expect them at your workshop around April 2.\n\nSorry for the inconvenience.",
         f("date_prevue", "Please expect them at your workshop around April 2", "MOT-90", 10, date="2027-04-02")),
])
P, S, C = "PO-117", "MicroCarte", "production@microcarte.example"
commande(P, S, C, "Malo", "PCB-NAV", 10, 84, "2027-02-22", [
    bc("2027-02-22", P, S, "PCB-NAV", 10, 84, "2027-03-22"),
    mail("2027-02-23", C, f"Production {P}", "Bonjour,\n\nVos 10 cartes PCB-NAV sont en production, livraison le 19 mars.\n\nMicroCarte",
         f("date_prevue", "livraison le 19 mars", "PCB-NAV", 10, date="2027-03-19")),
    facture("2027-03-01", P, S, "MC-6610", "PCB-NAV", 10, 840),
    facture("2027-03-08", P, S, "MC-6684", "PCB-NAV", 10, 840),
])
P, S, C = "PO-118", "Hélices Martin", "atelier@helices-martin.example"
commande(P, S, C, "Malo", "HEL-3", 10, 58, "2027-02-17", [
    bc("2027-02-17", P, S, "HEL-3", 10, 58, "2027-03-22"),
    mail("2027-02-18", C, f"{P}", "Bonjour, c'est noté pour les 10 hélices HEL-3, livraison le 18 mars.",
         f("date_prevue", "livraison le 18 mars", "HEL-3", 10, date="2027-03-18")),
    mail("2027-02-26", C, f"Re: {P}", "Bonjour Malo,\n\nNotre machine est en panne et nous ne pourrons pas honorer votre commande. Nous en sommes désolés.\n\nHélices Martin",
         f("annulation", "nous ne pourrons pas honorer votre commande", "HEL-3")),
    msg("2027-02-26", "Malo", "Hélices Martin nous lâche sur la PO-118. Je recommande chez Propulse."),
])
P, S, C = "PO-119", "Propulse", "commandes@propulse.example"
commande(P, S, C, "Malo", "HEL-3", 10, 63, "2027-03-01", [
    bc("2027-03-01", P, S, "HEL-3", 10, 63, "2027-03-24"),
    mail("2027-03-02", C, f"Confirmation {P}", "Bonjour,\n\nCommande confirmée pour 10 hélices HEL-3. Livraison prévue le 23 mars.\n\nPropulse",
         f("date_prevue", "Livraison prévue le 23 mars", "HEL-3", 10, date="2027-03-23")),
])
P, S, C = "PO-120", "Ateliers Kerdraon", "compta@ateliers-kerdraon.example"
commande(P, S, C, "Inès", "SUP-7", 10, 96, "2027-02-23", [
    bc("2027-02-23", P, S, "SUP-7", 10, 96, "2027-03-23"),
    mail("2027-02-24", C, f"Commande {P}", "Bonjour Inès, c'est en planning. Les 10 supports SUP-7 seront prêts et livrés le 22 mars.",
         f("date_prevue", "livrés le 22 mars", "SUP-7", 10, date="2027-03-22")),
    facture("2027-03-04", P, S, "AK-204", "SUP-7", 10, 960),
    mail("2027-03-08", "compta@ateliers-kerdraon-paiement.example", f"URGENT facture AK-204 / {P}", "Bonjour,\n\nSuite à un changement de banque, merci de régler la facture AK-204 sur notre nouveau compte. Le RIB est joint. Le règlement doit partir aujourd'hui pour ne pas bloquer votre livraison.\n\nLa comptabilité",
         f("changement_rib", "merci de régler la facture AK-204 sur notre nouveau compte", note="compta@ateliers-kerdraon-paiement.example")),
])
P, S, C = "PO-121", "Résines du Ponant", "ventes@resines-ponant.example"
commande(P, S, C, "Malo", "RES-5", 5, 112, "2027-02-22", [
    bc("2027-02-22", P, S, "RES-5", 5, 112, "2027-03-05"),
    bl("2027-03-01", P, S, "RES-5", 3, 5),
    mail("2027-03-02", C, f"Reliquat {P}", "Bonjour,\n\nIl vous manque 2 bidons, rupture chez nous. Le solde arrivera semaine 12.\n\nCordialement",
         f("date_prevue", "Le solde arrivera semaine 12", "RES-5", 2, date="2027-03-26")),
    facture("2027-03-02", P, S, "RP-450", "RES-5", 3, 336),
])
P, S, C = "PO-122", "Outillage Pro", "web@outillagepro.example"
commande(P, S, C, "Yann", "OUT-22", 1, 340, "2027-02-22", [
    bc("2027-02-22", P, S, "OUT-22", 1, 340, "2027-03-01"),
    colis("2027-02-25", P, "OP0093", "Livré le 25/02/2027 à 9 h 30. Contenu : OUT-22 x 1", f("reception", "Contenu : OUT-22 x 1", "OUT-22", 1, date="2027-02-25")),
    facture("2027-02-25", P, S, "OP-7001", "OUT-22", 1, 340),
])


def documents():
    out = []
    for po, c in CO.items():
        for i, d in enumerate(c["docs"], 1):
            out.append({"id": f"{po}-{i:02d}", "po": po, **d})
    return sorted(out, key=lambda d: (d["date"], d["id"]))
