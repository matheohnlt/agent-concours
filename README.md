# agent-concours

Agent 100 % automatique qui, chaque jour :

1. **collecte** les jeux concours français sur [Le Démon du Jeu](https://www.ledemondujeu.com) et [Jeu-concours.biz](https://www.jeu-concours.biz) (tirages au sort et instants gagnants) ;
2. **filtre** : un lot pertinent d'au moins 100 € (argent d'abord, puis high-tech, consoles, grosses cartes cadeaux, voitures ; pas de voyage, d'électroménager ni de mode). Valeur estimée quand elle manque, seulement sur les concours sérieux ;
3. **participe** seul aux concours « laissez vos coordonnées » avec l'adresse mail dédiée. Il répond aux questionnaires quand l'annuaire publie les réponses. Il ignore les sites avec captcha, les créations de compte, les quiz sans réponse connue, les réseaux sociaux, les achats et les cartes bancaires. Il décoche les cases « offres partenaires » facultatives ;
4. **gère la boîte mail** dédiée : tri en libellés (`Concours/Gagné`, `Confirmations`, `Pubs`, `Suspect`), confirmation des participations, pubs mises à la corbeille au bout de 30 jours ;
5. **prévient sur WhatsApp** à chaque gain probable, plus un résumé chaque dimanche.

Il tourne gratuitement sur GitHub Actions (`.github/workflows/agent.yml`) et ne consomme aucun token d'IA.

## Mise en route (une seule fois)

Dans **Settings → Secrets and variables → Actions → New repository secret**, créer :

| Secret | Contenu |
|---|---|
| `GMAIL_ADDRESS` | l'adresse Gmail dédiée |
| `GMAIL_APP_PASSWORD` | le mot de passe d'application Gmail (16 lettres, pas le vrai mot de passe) |
| `CALLMEBOT_PHONE` | ton numéro au format international, ex. `+33612345678` |
| `CALLMEBOT_APIKEY` | la clé reçue de CallMeBot sur WhatsApp |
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
- Les sites avec captcha (nombreux) sont ignorés.
- X (Twitter) viendra dans un second temps. Instagram est volontairement exclu (bannissement rapide).

## Commandes

```bash
python -m agent.main preview          # liste les concours retenus
python -m agent.main run --dry-run    # remplit sans envoyer
python -m agent.main run              # passage complet
python -m agent.main mail             # tri de la boîte mail
python -m agent.main summary          # résumé WhatsApp
python -m pytest -q                   # tests
```

Le fichier [CORRECTIONS.md](CORRECTIONS.md) trace les corrections et améliorations successives.
