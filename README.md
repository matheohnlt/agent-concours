# agent-concours

Agent 100 % automatique qui, chaque jour :

1. **collecte** les jeux concours sur [Le Démon du Jeu](https://www.ledemondujeu.com) et [Jeu-concours.biz](https://www.jeu-concours.biz) (tout le site : catégories, fréquences, nouveautés, clôtures), plus les concours **ouverts à l'international** listés sur [Contestgirl](https://www.contestgirl.com) ;
2. **filtre** : tout concours dont un lot vaut au moins 100 €, quelle que soit la catégorie (argent joué en premier, puis gros lots, high-tech, cartes cadeaux, puis le reste par valeur). Valeur estimée quand elle manque, seulement sur les concours sérieux ;
3. **participe** seul, avec 3 navigateurs en parallèle et l'adresse mail dédiée, aux formulaires en français, anglais, allemand, néerlandais, espagnol et italien (y compris en plusieurs étapes ou dans un nouvel onglet). Il répond aux questionnaires quand l'annuaire publie les réponses. Il ignore les captchas à résoudre, les créations de compte, les réseaux sociaux, les achats et les cartes bancaires. Il décoche les cases « offres partenaires » facultatives ;
4. **gère la boîte mail** dédiée : tri en dossiers (`Concours Gagné`, `Concours Confirmations`, `Concours Pubs`, `Concours Suspect`), confirmation des participations, pubs mises à la corbeille au bout de 30 jours ;
5. **te prévient par mail**, sur ton adresse principale, à chaque gain probable (le mail de l'organisateur est joint, pour pouvoir répondre vite).

Il tourne gratuitement sur GitHub Actions (`.github/workflows/agent.yml`) et ne consomme aucun token d'IA.

## Mise en route (une seule fois)

Dans **Settings → Secrets and variables → Actions → New repository secret**, créer :

| Secret | Contenu |
|---|---|
| `MAIL_ADDRESS` | l'adresse GMX dédiée (ex. `prenom.concours@gmx.fr`) |
| `MAIL_PASSWORD` | le mot de passe de ce compte GMX (compte qui ne sert qu'aux concours) |
| `NOTIFY_EMAIL` | ton adresse principale, celle que tu regardes souvent (pour les alertes de gain) |
| `CIVILITE` | `M` ou `Mme` |
| `PRENOM`, `NOM` | ton prénom et ton nom |
| `DATE_NAISSANCE` | `JJ/MM/AAAA` |
| `ADRESSE`, `CODE_POSTAL`, `VILLE` | ton adresse postale (pour recevoir les lots) |
| `TELEPHONE` | ton numéro au format `06…` (certains formulaires l'exigent) |

Tant que l'identité est incomplète, l'agent fonctionne en **test à blanc** : il remplit les formulaires sans jamais les envoyer.

## Sécurité

- Les données personnelles ne sont que dans les secrets chiffrés de GitHub, jamais dans le code ni l'historique, et elles sont masquées dans les journaux.
- L'agent ne clique que sur les liens de confirmation des sites où il a joué, n'ouvre aucune pièce jointe, et signale comme suspect tout « vous avez gagné » d'un expéditeur inconnu.
- Un vrai organisateur ne demande jamais de payer ni de coordonnées bancaires pour recevoir un lot.

## Limites connues

- Beaucoup de règlements interdisent la participation automatisée : un gain peut être annulé si l'organisateur le détecte.
- Les sites qui affichent un captcha à résoudre (nombreux) sont ignorés. Un reCAPTCHA invisible (simple badge) n'empêche pas d'essayer ; si un défi apparaît après l'envoi, l'agent abandonne.
- Concours étrangers : seuls ceux ouverts à l'international sont joués (ailleurs, un gain serait refusé à une adresse française).
- Dépôt privé = 2 000 minutes GitHub par mois : le premier passage du jour joue 40 min, les rattrapages 10 min.
- X (Twitter) viendra dans un second temps. Instagram est volontairement exclu (bannissement rapide).

## Commandes

```bash
python -m agent.main preview          # liste les concours retenus
python -m agent.main run --dry-run    # remplit sans envoyer
python -m agent.main run              # passage complet
python -m agent.main mail             # tri de la boîte mail
python -m agent.main summary          # résumé de la semaine
python -m agent.main test-alerte      # mail de test sur l'adresse principale
python -m pytest -q                   # tests
```

Le fonctionnement technique est détaillé dans [ARCHITECTURE.md](ARCHITECTURE.md). Le fichier [CORRECTIONS.md](CORRECTIONS.md) trace les corrections et améliorations successives.
