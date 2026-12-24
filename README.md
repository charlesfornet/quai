# Quai

Une petite entreprise de matériel commande chaque semaine des dizaines de pièces. Les réponses arrivent partout : mails, PDF, suivis de colis, messages d'équipe. Quai les lit et répond à une question : **est-ce que tout sera là pour l'essai, et sinon, qu'est-ce qui bloque ?**

Projet de Charles Fornet, conçu et construit en pilotant des agents IA. L'entreprise, les fournisseurs et les 90 documents sont fictifs.

## Comment ça marche

1. **Lire** (`lecteur_ia.py`) : l'IA transforme chaque document en faits (« 2 batteries promises le 19 mars ») et recopie le passage qui le prouve. Un fait sans passage exact est jeté.
2. **Conclure** (`registre.py`) : des règles écrites, sans IA, reconstituent chaque commande et repèrent retards, livraisons partielles, doublons, écarts de prix et changements de RIB.
3. **Montrer** (`site/`) : un verdict par événement, la preuve de chaque ligne, les relances à relire. Rien ne part tout seul.

## Fiabilité

Les faits à trouver sont connus d'avance, donc chaque lecteur est noté (`python -m quai.mesure`).

- Sans IA : 71/90 faits, 4 inventés, 15/24 commandes justes
- Avec IA : à lancer avec une clé (onglet Actions, « Quai », case « lecture_ia »).

Tant que l'IA n'a pas tourné, le site utilise la lecture de référence, et le dit.

## Lancer

    pip install -r requirements.txt      # et pdftotext (paquet poppler-utils)
    python -m quai.corpus                # réécrit les documents
    pytest -q
    python -m quai.site && python -m http.server -d site

## Limites

- Documents fictifs : de vraies boîtes mail seront plus difficiles.
- Chaque document est déjà rattaché à sa commande. En vrai, il faut aussi trouver laquelle.
- Aucun branchement à une vraie messagerie. Dans une entreprise de défense, il faudrait d'abord décider où les données sont lues et par quel modèle.
