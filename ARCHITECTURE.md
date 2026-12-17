# Comment marche l'agent (explication technique)

## Où ça tourne

Il n'y a pas de serveur à toi. L'agent tourne sur **GitHub Actions**, le service d'intégration continue de GitHub :

- à chaque déclenchement, GitHub démarre une **machine virtuelle Ubuntu neuve** (2 cœurs, 7 Go de RAM) dans ses datacenters (Azure, aux États-Unis) ;
- le workflow `.github/workflows/agent.yml` y clone le dépôt, installe Python 3.12, les dépendances et un Chromium sans écran (Playwright), lance l'agent, puis la machine est détruite ;
- rien ne reste sur la machine : la seule mémoire entre deux passages est le fichier `data/history.json`, que le workflow recommite dans le dépôt à la fin de chaque passage ;
- dépôt privé : 2 000 minutes gratuites par mois. Un passage complet prend environ 15 à 40 minutes, le tri des mails 1 à 2 minutes, soit largement moins que la limite.

### Fréquence (cron, heure UTC)

| Quand | Quoi |
|---|---|
| tous les jours à 05:43, 10:43 et 16:43 UTC (6 h 43, 11 h 43, 17 h 43 à Paris en hiver) | passage complet : collecte, filtre, participations, puis tri des mails. Le premier qui démarre fait le travail ; les suivants rattrapent seulement ce qui a été manqué |
| tous les jours à 20:11 UTC | tri de la boîte mail seul |
| à la main (onglet Actions → Run workflow) | `run`, `preview`, `mail`, `summary`, `test-alerte`, avec option « à blanc » |

GitHub retarde souvent les tâches planifiées de plusieurs heures, et en saute parfois (constaté le 17/12 : le passage du matin n'a jamais démarré). D'où les trois créneaux, à des minutes peu demandées.

## Le parcours d'un passage (`python -m agent.main run`)

```
annuaires ──► collecte ──► filtre ──► historique ──► navigateur ──► résultat ──► history.json
(LDDJ, JCB)   (requests     (règles     (déjà joué ?)   (Playwright)   (entered /      + alertes mail
               + BS4)        Python)                                    skipped / …)
```

1. **Collecte** (`agent/sources/`). Requêtes HTTP simples (`requests`) sur les pages publiques de Le Démon du Jeu et Jeu-concours.biz, analysées avec BeautifulSoup. Chaque concours devient un objet `Contest` : organisateur, lots (une ligne par lot), principe, conditions, date de fin, icônes (instant gagnant, quotidien, Instagram…), réponses aux questions si l'annuaire les donne, et le lien de redirection vers le vrai site.
2. **Filtre** (`agent/filtering.py`). Pur Python, sans IA :
   - écarte ce qu'on ne sait pas faire proprement (réseaux sociaux, sondages, achats, carte bancaire, quiz sans réponse, conditions du type « client SFR ») ;
   - pour chaque ligne de lot : catégorie (argent, gros lot, high-tech, carte cadeau d'une grande enseigne), exclusions (voyage, électroménager, mode…), valeur lue dans le texte (« valeur 890 € », « (1229€) ») ou estimée via une table de prix prudents si l'organisateur paraît sérieux ;
   - garde le concours si un lot pertinent vaut au moins 100 €, et trie : argent d'abord, puis gros lots, high-tech, cartes cadeaux.
3. **Historique** (`agent/storage.py`). Décide si on joue : jamais rejoué un concours unique, une fois par jour pour un quotidien, une fois par semaine pour un hebdo ; un échec est retenté au bout de 7 jours. Un même concours vu sur les deux annuaires n'est joué qu'une fois (on mémorise l'adresse de la page finale).
4. **Participation** (`agent/participate.py` + `agent/form_scan.js`). Pour chaque concours, un contexte Chromium neuf (langue et fuseau français, cookies vierges) :
   - ouvre le lien, refuse les cookies non essentiels si une bannière le permet ;
   - injecte `form_scan.js` dans la page et dans chaque iframe : il détecte les captchas (reCAPTCHA, hCaptcha, Turnstile…), repère le formulaire du concours (celui qui parle de règlement / participation, pas la newsletter du site), et décrit chaque champ (libellé, type, obligatoire ou non) ;
   - si aucun formulaire n'est visible, clique sur un bouton « Je participe / Jouer » et recommence (jusqu'à 2 fois) ;
   - associe chaque champ à une donnée (prénom, nom, e-mail, date de naissance en un ou trois champs, adresse, code postal, ville, pays, téléphone, civilité) avec des expressions régulières ; coche le règlement, décoche les offres partenaires facultatives, laisse vides les pièges anti-robot ;
   - abandonne proprement si un champ obligatoire est inconnu, si un mot de passe est demandé (création de compte) ou s'il y a un captcha ;
   - envoie, attend, puis lit la page : « merci », « participation enregistrée », « perdu » = participation faite ; « vous avez gagné » = alerte immédiate.
5. **Boîte mail** (`agent/mailbox.py`). Connexion IMAP à la boîte GMX dédiée (`imap.gmx.com:993`, SSL ; envoi des alertes par `mail.gmx.com:587`, STARTTLS). Chaque mail de la boîte de réception est classé puis déplacé dans un dossier :
   - **Gagné** : formulation de gain + expéditeur d'un site où l'agent a joué → alerte mail vers ton adresse principale, avec l'original en pièce jointe ;
   - **Suspect** : formulation de gain mais expéditeur inconnu → alerte « probable arnaque » ;
   - **Confirmations** : l'agent appelle le lien de confirmation, uniquement s'il pointe vers un site où il a joué ;
   - **Pubs** : le reste, mis à la corbeille au bout de 30 jours.
   Aucune pièce jointe n'est ouverte, aucun contenu de mail n'est exécuté.
6. **Sauvegarde et santé**. `data/history.json` garde les participations 180 jours (les gains à vie). Des alertes mail (au plus une tous les 3 jours par sujet) signalent un annuaire qui ne renvoie plus rien ou une journée sans aucune participation réussie. Si le job plante, une alerte part aussi.

## Secrets et sécurité

- Les données personnelles et mots de passe sont des **secrets GitHub** : chiffrés, injectés comme variables d'environnement seulement pendant le job, jamais visibles dans le code, et masqués automatiquement dans les journaux (par GitHub et par `agent/log.py`).
- L'historique ne contient aucune donnée personnelle (seulement concours, dates, résultats).
- Le jeton du workflow a seulement le droit d'écrire dans ce dépôt (pour l'historique).

## Limites

- Les machines GitHub sont aux États-Unis : certains sites « France uniquement » le détectent. Si ça bloque trop, on pourra faire tourner le même code sur un petit serveur en France (quelques euros par mois) sans rien réécrire.
- La reconnaissance des formulaires repose sur des règles : chaque site un peu exotique peut demander un ajustement, noté dans `CORRECTIONS.md`.
- Beaucoup de règlements interdisent l'automatisation : un gain peut être refusé.

## Plan des fichiers

```
agent/
  main.py            commandes run / mail / summary / preview / test-alerte
  config.py          réglages et lecture des secrets
  models.py          objet Contest
  sources/           un fichier par annuaire
  filtering.py       règles de pertinence et de valeur
  participate.py     pilotage du navigateur
  form_scan.js       analyse des formulaires dans la page
  mailbox.py         tri IMAP et détection des gains
  notify.py          alertes mail (et WhatsApp optionnel)
  storage.py         historique et anti-doublons
tests/               21 tests sur des pages et formulaires d'essai
data/history.json    mémoire de l'agent (créée au premier passage)
```
