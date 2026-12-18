# Fichier de corrections

Journal des corrections, ajustements et décisions, du plus récent au plus ancien.

## 2026-12-18 – Premier passage de la nouvelle version (12 h 41)

Bilan : 3 927 concours collectés, 403 retenus, 286 à jouer, tous joués en 21 min (3 navigateurs) : **30 participations envoyées** (contre 6 la veille), 184 ignorés, 69 échecs. Boîte mail : 2 confirmations, 2 pubs, aucun gain.
Causes : aucun formulaire trouvé 115, résultat inconnu après envoi 38, captcha 32 (+6 après envoi), délai dépassé 21, création de compte 13, refus du site 10.

Corrections :
- Un même concours listé sur les deux annuaires était joué deux fois (Cdiscount, Lonely Planet, Atelier Tuffery…, 9 cas). Les concours de même organisateur et même date de fin venant d'annuaires différents sont maintenant regroupés avant le passage, et le résultat est enregistré pour les deux.
- Contestgirl n'a renvoyé aucune page depuis GitHub ce midi (alors qu'il répondait la nuit) : le code HTTP est maintenant écrit dans le journal pour comprendre.
- « Aucun formulaire trouvé » (surtout des sites de presse : Courrier Picard, Europe 1, Nice-Matin, Ici…) : le journal note maintenant le nombre de champs visibles et les sites des cadres de la page, pour corriger au prochain passage.

## 2026-12-18 – Dépôt public : plus de temps de jeu

- Mathéo a choisi de rendre le dépôt public (minutes GitHub illimitées). Vérifié avant : aucun secret ni donnée personnelle dans le code ni dans l'historique git (adresses d'exemple seulement ; identité, mail et mots de passe sont des secrets GitHub, qui restent cachés).
- Le workflow lit lui-même si le dépôt est public : public = 100 min de jeu à chaque créneau (job limité à 120 min) ; privé = 40 min puis 10 min de rattrapage, comme avant. Rien à changer à la main si le dépôt repasse en privé.

## 2026-12-18 (nuit) – Participer au maximum

Demande de Mathéo : « dès qu'il y a un lot à plus de 100 €, on y va, dans chaque pays ».
Constat sur les passages du 16 et 17/12 : 128 concours tentés, 61 ignorés pour captcha, 40 « aucun formulaire trouvé », 12 échecs après envoi, 6 participations. Jeu-concours.biz annonce ~1 800 concours en cours mais l'agent n'en lisait que ~220 (6 pages).

Corrections :
- Filtre : plus aucune catégorie exclue (voyages, électroménager, mode, cartes cadeaux de toute enseigne… comptent aussi). Seule la valeur compte : au moins 100 €, lue ou estimée (nouvelles estimations : séjour 800 €, croisière 1 500 €, Thermomix 1 400 €, Dyson 450 €…). Restent écartés : bons de réduction, paris sportifs, lots « surprise ».
- Questions, quiz et principes inconnus ne sont plus écartés d'office : le navigateur essaie et abandonne seulement s'il ne sait pas répondre. Correction d'un bug : « sans obligation d'achat » faisait écarter le concours (le mot « achat »).
- Jeu-concours.biz : ~110 pages lues (toutes les catégories de lots, quotidiens/hebdos/mensuels, étoiles, instants gagnants, nouveautés des 21 derniers jours, clôtures des 60 prochains jours) avec suivi des pages suivantes.
- Nouvelle source internationale : Contestgirl (concours nord-américains), en ne gardant que ceux marqués « international / worldwide » ; les autres sont réservés aux résidents US/Canada et un gain serait refusé. Valeurs converties ($ ×0,86, £ ×1,15).
- Captcha : on ignore toujours tout site qui affiche un captcha à résoudre (case « je ne suis pas un robot », images, code). Avant, le simple mot « captcha » dans le code de la page suffisait, y compris pour un reCAPTCHA invisible (petit badge, rien à résoudre). Ces pages sont maintenant tentées ; si un défi apparaît après l'envoi, l'agent abandonne (« captcha après envoi »). Les cadres des fournisseurs de captcha ne sont plus analysés comme des formulaires.
- Formulaires en plusieurs écrans (e-mail puis coordonnées) : jusqu'à 3 écrans remplis.
- Bouton « Participer » qui ouvre le jeu dans un nouvel onglet : l'agent suit l'onglet.
- Formulaires étrangers : libellés, cases de consentement, boutons et messages de réussite en anglais, allemand, néerlandais, espagnol et italien ; pays « France / Frankreich / Francia… » ; champ « State / Province / Région » (Marne, Grand Est ou « Outside US »).
- 3 navigateurs en parallèle (≈ 3 fois plus de concours joués par minute). Si deux annuaires mènent à la même page pendant le même passage, c'est compté « doublon parallèle ».
- Minutes GitHub (dépôt privé, 2 000 min/mois) : si le passage du jour a tout joué, les créneaux suivants ne font que trier les mails ; sinon ils rattrapent 10 min au plus. Option `--force` pour rejouer à la main.
- Hors périmètre, volontairement non fait : automatisation de comptes de réseaux sociaux (faux comportement humain, likes/follows automatiques, contournement de la détection de robots).

## 2026-12-17 – Plus de participations

Bilan du premier vrai passage : 4 envoyées sur 9 à jouer. Sur 1 593 concours : 978 sur les réseaux sociaux (exclus volontairement), 363 sans lot pertinent ≥ 100 €, 182 jugés « impossibles à automatiser », 58 retenus, dont ~25 avec captcha.

Corrections :
- « Inscrivez-vous » n'est plus un motif d'exclusion (c'est souvent juste le formulaire). Les vraies créations de compte sont repérées sur la page (champ mot de passe). Les mots « photo » et « vidéo » n'excluent plus que les concours où il faut envoyer une photo ou une vidéo.
- Nouvelle catégorie « revendable » : tout lot non exclu dont la valeur affichée est d'au moins 300 € (ex. guitare Fender à 4 254 €), conformément à « tout produit qui peut se revendre ». Il passe après l'argent, les gros lots, le high-tech et les cartes cadeaux.
- Questions subsidiaires : l'estimation publiée par Jeu-concours.biz (« +/- 8000 participants ») sert de réponse.
- Formulaires chargés tard en JavaScript : l'agent attend jusqu'à 8 s qu'un champ e-mail apparaisse, et fait défiler la page.
- Exclus explicitement : « trouvez les 7 différences », « actions à réaliser / visiter des pages ».

## 2026-12-17 – Planification plus robuste

- Constat : le passage planifié de 07:17 UTC n'a jamais démarré, et le tri de 18:05 est parti avec 3 h de retard. GitHub ne garantit pas l'heure des tâches planifiées.
- Correction : trois créneaux de passage par jour (05:43, 10:43, 16:43 UTC) plus un tri du soir. L'historique évite toute double participation : les créneaux suivants ne font que rattraper.

## 2026-12-16 – Premier passage à blanc (GitHub Actions)

Résultat : 1 558 concours collectés (Le Démon du Jeu 1 340, Jeu-concours.biz 218), 58 retenus, 10 formulaires remplis correctement (Fnac, Cdiscount, Maison et Domotique, Fromagerie Milleret…), 25 ignorés pour captcha, 20 « aucun formulaire trouvé », 1 erreur de redirection. Les deux annuaires répondent bien depuis les serveurs GitHub.

Corrections :
- Filtre trop large : des lots « voiture » passaient alors qu'il s'agissait de traversées en ferry ou de locations Avis. Une exclusion (voyage, location…) l'emporte maintenant toujours, et « moto / voiture » ne compte que pour un véhicule à gagner (« 1 moto », « une voiture »), pas un kit ou une veste moto.
- Exclus aussi : bons de réduction (IKEA 2000 € « sur un achat »), paris sportifs (Winamax), jeux vidéo « sur PS5 » (ce n'est pas la console), lots « surprise ».
- Bouton d'entrée : « Jouez ! », « Tentez », « Commencez », « Accéder au jeu » sont maintenant reconnus (ex. Speedy).

## 2026-12-16 – Passage de Gmail à GMX

- Google bloquait la création du Gmail : la boîte dédiée devient une adresse GMX.fr.
- Connexion IMAP `imap.gmx.com:993` (SSL), envoi des alertes par `mail.gmx.com:587` (STARTTLS), identifiant = adresse complète, mot de passe du compte. Serveurs modifiables par variables `MAIL_IMAP_HOST`, `MAIL_SMTP_HOST`… au besoin.
- Secrets renommés : `MAIL_ADDRESS` et `MAIL_PASSWORD` (au lieu de `GMAIL_*`).
- Plus de logique propre à Gmail : vrais dossiers IMAP (« Concours Gagné », « Concours Pubs »…), corbeille trouvée par l'attribut \Trash ou par son nom (Corbeille, Trash…), suppression directe sinon.
- Test ajouté avec un faux serveur IMAP.

## 2026-12-16 – Surveillance et durée

- Alerte mail (au plus tous les 3 jours) si un annuaire ne renvoie plus aucun concours (site modifié ou blocage) ou si une journée finit sans aucune participation réussie.
- Chaque passage enregistre le nombre de concours par source et les principales causes d'abandon, pour que Claude puisse diagnostiquer sans relancer.
- Passage limité à 40 minutes (le job GitHub est coupé à 60) : le reste est joué le lendemain.
- Ajout de `ARCHITECTURE.md` : explication technique complète.

## 2026-12-16 – Alertes par mail au lieu de WhatsApp

- CallMeBot n'accepte plus de nouveaux utilisateurs : les alertes passent par mail, envoyées depuis la boîte dédiée vers l'adresse principale de Mathéo (secret `NOTIFY_EMAIL`), avec le mail de l'organisateur joint.
- Plus de résumé hebdomadaire automatique : Claude donne les nouvelles dans la conversation du projet (l'historique est dans `data/history.json`).
- Test : Actions → Agent concours → Run workflow → `test-alerte`.

## 2026-12-16 (nuit) – Deuxième source et questionnaires

- Ajout de Jeu-concours.biz comme source (nouveautés, bientôt clos, meilleurs, tirages, quotidiens, high-tech).
- Jeu-concours.biz publie souvent les réponses aux questions : l'agent répond maintenant aux questionnaires quand les réponses sont connues (cases à cocher et champs texte), et les ignore sinon (questions qui changent chaque jour).
- Doublons : un même concours listé sur les deux annuaires n'est joué qu'une fois (adresse de la page mémorisée).
- Nouvelles exclusions vues sur les vrais concours : « Nécessite une ligne SFR active », jeux sur présentation d'une carte.
- Vu sur un vrai concours (Maison et Domotique, serrure Nuki 459 €) : la page contient aussi un formulaire newsletter avec un champ e-mail. L'agent choisit maintenant le formulaire qui parle de règlement / participation et qui a le plus de champs, pas le premier champ e-mail venu.
- Même page : piège anti-robot « Ne pas remplir ». Vérifié par un test : l'agent laisse ces champs vides.
- Les objets connectés (serrures, caméras, thermostats…) comptent comme high-tech.
- ⚠️ Limite découverte : ce même site détecte une connexion depuis les États-Unis. Les serveurs gratuits de GitHub sont aux États-Unis, donc certains concours « France uniquement » pourraient refuser ou annuler la participation. Solution possible plus tard : un petit serveur ou un proxy en France (payant, quelques euros par mois).

## 2026-12-15 – Test WhatsApp

- Ajout de la commande `whatsapp` (Actions → Agent concours → Run workflow → whatsapp) pour vérifier CallMeBot sans attendre un gain.

## 2026-12-15 – Version 1

- Base : pas d'outil existant complet en français. Inspiré de Yatcobot / BotTwitter (X) et des scripts Selenium de concours ; réécrit avec Playwright.
- Source retenue : Le Démon du Jeu (structure stable en `<article>`, pas de connexion requise). Jeu-concours.biz et Dealabs à ajouter ensuite.
- Constat sur un vrai site (Merinos, lot 215 €) : protégé par reCAPTCHA invisible → la détection du captcha cherche aussi les mentions « protégé par reCAPTCHA » dans la page.
- Écartés volontairement : réseaux sociaux, panels de sondages (Opinagora, Surveylama…), jeux réservés aux porteurs d'une carte bancaire (Priceless), quiz, achats.
- Choix « case offres partenaires » : décochée si facultative (moins de spam).
- Valeur estimée seulement si l'organisateur est identifiable (nom de domaine) ou a au moins 3 commentaires.

## À faire

- Vérifier sur le premier vrai passage les nouvelles pages de Jeu-concours.biz et la lecture de Contestgirl (écrites sans pouvoir ouvrir ces sites depuis l'environnement de Claude).
- Autres annuaires étrangers ouverts à l'international (à évaluer).
- Ajouter Dealabs comme source.
- Ajouter X (Twitter) après validation du compte.
- Ajuster les mots-clés après les premiers passages réels (voir le résumé hebdomadaire).
