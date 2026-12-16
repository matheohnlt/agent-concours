# agent-concours

Agent 100 % automatique qui, chaque jour :

1. **collecte** les jeux concours français sur [Le Démon du Jeu](https://www.ledemondujeu.com) et [Jeu-concours.biz](https://www.jeu-concours.biz) (tirages au sort et instants gagnants) ;
2. **filtre** : un lot pertinent d'au moins 100 € (argent d'abord, puis high-tech, consoles, grosses cartes cadeaux, voitures ; pas de voyage, d'électroménager ni de mode). Valeur estimée quand elle manque, seulement sur les concours sérieux ;
3. **participe** seul aux concours « laissez vos coordonnées » avec l'adresse mail dédiée. Il répond aux questionnaires quand l'annuaire publie les réponses. Il ignore les sites avec captcha, les créations de compte, les quiz sans réponse connue, les réseaux sociaux, les achats et les cartes bancaires. Il décoche les cases « offres partenaires » facultatives ;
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
- Les sites avec captcha (nombreux) sont ignorés.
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
