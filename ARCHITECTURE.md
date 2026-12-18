# Comment marche l'agent (explication technique)

## Où ça tourne

Il n'y a pas de serveur à toi. L'agent tourne sur **GitHub Actions**, le service d'intégration continue de GitHub :

- à chaque déclenchement, GitHub démarre une **machine virtuelle Ubuntu neuve** (2 cœurs, 7 Go de RAM) dans ses datacenters (Azure, aux États-Unis) ;
- le workflow `.github/workflows/agent.yml` y clone le dépôt, installe Python 3.12, les dépendances et un Chromium sans écran (Playwright), lance l'agent, puis la machine est détruite ;
- rien ne reste sur la machine : la seule mémoire entre deux passages est le fichier `data/history.json`, que le workflow recommite dans le dépôt à la fin de chaque passage ;
- dépôt privé : 2 000 minutes gratuites par mois (≈ 66 par jour). Budget prévu : le premier passage du jour joue au plus 40 min (+ ≈ 7 min d'installation et de collecte), les créneaux suivants ne font que le tri des mails si ce passage a tout joué, sinon ils rattrapent pendant 10 min au plus. Réglable par les variables `MAX_RUN_MINUTES`, `CATCHUP_RUN_MINUTES` et `WORKERS`. Un dépôt public aurait des minutes illimitées.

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
(LDDJ, JCB,   (requests     (règles     (déjà joué ?)   (Playwright)   (entered /      + alertes mail
               + BS4)        Python)                                    skipped / …)
```

1. **Collecte** (`agent/sources/`). Requêtes HTTP simples (`requests`) sur les pages publiques de Le Démon du Jeu (≈ 1 300 concours), Jeu-concours.biz (≈ 110 pages : catégories de lots, fréquences, étoiles, nouveautés des 21 derniers jours, clôtures des 60 prochains jours, avec suivi des pages suivantes) et Contestgirl (concours nord-américains, seuls ceux marqués « international / worldwide » sont gardés, valeurs converties de $ en €), analysées avec BeautifulSoup. Chaque concours devient un objet `Contest` : organisateur, lots (une ligne par lot), principe, conditions, date de fin, icônes (instant gagnant, quotidien, Instagram…), réponses aux questions si l'annuaire les donne, et le lien de redirection vers le vrai site.
2. **Filtre** (`agent/filtering.py`). Pur Python, sans IA :
   - écarte ce qu'on ne sait pas faire seul (réseaux sociaux, sondages, achats, carte bancaire, SMS, courrier, envoi de photo, conditions du type « client SFR » ou « résident belge ») ;
   - pour chaque ligne de lot : valeur lue dans le texte (« valeur 890 € », « (1229€) », « worth $1,500 ») ou estimée via une table de prix prudents si l'organisateur paraît sérieux ; seuls les bons de réduction et paris sportifs ne comptent pas comme lots ;
   - garde le concours dès qu'un lot vaut au moins 100 €, quelle que soit sa catégorie, et trie : argent d'abord, puis gros lots, high-tech, cartes cadeaux, puis le reste par valeur.
3. **Historique** (`agent/storage.py`). Décide si on joue : jamais rejoué un concours unique, une fois par jour pour un quotidien, une fois par semaine pour un hebdo ; un échec est retenté au bout de 7 jours. Un même concours vu sur les deux annuaires n'est joué qu'une fois (on mémorise l'adresse de la page finale).
4. **Participation** (`agent/runner.py`, `agent/participate.py` + `agent/form_scan.js`). Trois processus jouent en parallèle, chacun avec son Chromium ; le processus principal tient l'historique et reçoit les résultats au fil de l'eau. Pour chaque concours, un contexte Chromium neuf (langue et fuseau français, cookies vierges) :
   - ouvre le lien, refuse les cookies non essentiels si une bannière le permet ;
   - injecte `form_scan.js` dans la page et dans chaque iframe : il détecte les captchas à résoudre (case reCAPTCHA, grille d'images, hCaptcha, Turnstile, code à recopier…) ; un reCAPTCHA invisible (simple badge) n'empêche pas d'essayer. Il repère le formulaire du concours (celui qui parle de règlement / participation, pas la newsletter du site), et décrit chaque champ (libellé, type, obligatoire ou non) ;
   - si aucun formulaire n'est visible, clique sur un bouton « Je participe / Jouer / Enter / Teilnehmen » et recommence (jusqu'à 2 fois), en suivant le nouvel onglet s'il s'en ouvre un ;
   - associe chaque champ à une donnée (prénom, nom, e-mail, date de naissance en un ou trois champs, adresse, code postal, ville, pays, téléphone, civilité) avec des expressions régulières ; coche le règlement, décoche les offres partenaires facultatives, laisse vides les pièges anti-robot ;
   - abandonne proprement si un champ obligatoire est inconnu, si un mot de passe est demandé (création de compte) ou s'il y a un captcha ;
   - envoie, attend ; si un nouvel écran de formulaire apparaît (e-mail d'abord, coordonnées ensuite), le remplit aussi (3 écrans au plus) ; si un défi captcha apparaît, abandonne ; puis lit la page : « merci », « participation enregistrée », « perdu » = participation faite ; « vous avez gagné » = alerte immédiate.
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
  runner.py          3 navigateurs en parallèle
  participate.py     pilotage du navigateur
  form_scan.js       analyse des formulaires dans la page
  mailbox.py         tri IMAP et détection des gains
  notify.py          alertes mail (et WhatsApp optionnel)
  storage.py         historique et anti-doublons
tests/               41 tests sur des pages et formulaires d'essai
data/history.json    mémoire de l'agent (créée au premier passage)
```
