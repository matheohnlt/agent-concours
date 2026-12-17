# Fichier de corrections

Journal des corrections, ajustements et décisions, du plus récent au plus ancien.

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

- Ajouter Dealabs comme source.
- Ajouter X (Twitter) après validation du compte.
- Ajuster les mots-clés après les premiers passages réels (voir le résumé hebdomadaire).
