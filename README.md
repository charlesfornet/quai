# Quai

Une petite entreprise de matériel commande chaque semaine des dizaines de pièces. Les réponses arrivent partout : mails, PDF, suivis de colis, messages d'équipe. Quai les lit et répond à une question : **est-ce que tout sera là pour l'essai, et sinon, qu'est-ce qui bloque ?**

Projet de Charles Fornet, conçu et construit en pilotant des agents IA. L'entreprise, les fournisseurs et les 90 documents sont fictifs.

## Comment ça marche

1. **Relever** (`boite.py`) : une vraie boîte mail, consultée en lecture seule. Robots, listes et messages déjà vus sont ignorés. Les PDF joints sont lus.
2. **Rattacher** (`rattachement.py`) : retrouver la commande, même sans numéro. En cas de doute, une personne choisit.
3. **Lire** (`lecteur_ia.py`) : l'IA transforme le document en faits et recopie le passage qui le prouve. Un fait sans passage exact est jeté. Si l'IA est en panne, un lecteur à règles prend le relais, et la page le dit.
4. **Contrôler** (`controle.py`) : un mail vient de l'extérieur. Chaque champ est vérifié avant d'entrer dans le registre.
5. **Conclure** (`registre.py`) : des règles écrites, sans IA, reconstituent chaque commande et repèrent retards, livraisons partielles, doublons, écarts de prix et changements de RIB.
6. **Valider** (`file.py`) : chaque relance est un ticket GitHub. On corrige, on pose l'étiquette `envoyer`, le message part. Rien ne part sans ça.

Le tout tourne dans GitHub Actions (`.github/workflows/quai.yml`), programmé toutes les 10 minutes. En pratique GitHub espace beaucoup ces passages (3 en 11 heures au premier essai) : pour une démo, lancer le passage à la main.

La case « remise_a_zero » efface les mails reçus et rend le tableau de départ, sans relire les anciens.

## Brancher

Dans Settings, Secrets and variables, Actions :

| Secret | Rôle |
|---|---|
| `QUAI_ADRESSE` | une adresse Gmail. Quai n'y lit que les messages envoyés à `nom+quai@gmail.com` |
| `QUAI_MOT_DE_PASSE` | mot de passe d'application de cette adresse |
| `ANTHROPIC_API_KEY` | lecture par l'IA |

Sans eux, le site marche avec les documents de départ.

### Réveil immédiat (facultatif)

`outils/reveil.gs`, collé dans Google Apps Script avec le compte de la boîte, regarde chaque minute s'il y a un nouveau message pour `+quai` et lance un passage.

## Fiabilité

`python -m quai.mesure` compare chaque lecteur aux 90 faits connus d'avance, et teste le rattachement après avoir effacé les numéros de commande. Les résultats sont sur la page « Fiabilité ». Pour noter l'IA : onglet Actions, « Quai », case « lecture_ia ».

## Lancer chez soi

    pip install -r requirements.txt      # et pdftotext (paquet poppler-utils)
    pytest -q
    mkdir -p entrants && cp mon-mail.eml entrants/   # simule la boîte
    python -m quai.passe && python -m quai.site && python -m http.server -d site

## Données et limites

- Les documents de départ sont fictifs. De vraies boîtes mail seront plus difficiles.
- Le texte des mails reçus s'affiche sur la page publique, sans l'adresse. Il est gardé dans le cache de GitHub Actions, jamais dans le dépôt.
- Dans la démo, n'importe qui peut jouer le fournisseur. En entreprise, un expéditeur inconnu serait vérifié d'abord.
- Dans une entreprise de défense, il faudrait d'abord décider où les données sont lues, et par quel modèle.
