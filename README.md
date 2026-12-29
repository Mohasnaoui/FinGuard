# FinGuard — Détection de fraude bancaire et analyse des transactions

FinGuard évalue le risque d’un paiement, affiche les facteurs qui ont influencé le score et permet à un analyste de traiter les alertes. Spring Boot gère les opérations bancaires dans PostgreSQL. FastAPI expose le modèle XGBoost et ses explications SHAP à l’application. L’interface React permet de suivre la décision et son effet sur les soldes.

**Cas à explorer.** Deux achats de 20 000 DH sont authentifiés sur le même appareil. Le premier passe, le second demande une vérification. La console permet de distinguer le poids des habitudes de paiement dans le score du modèle et l’effet d’une règle métier liée aux signalements du commerçant.

**Données et sécurité.** Le projet fonctionne en local avec des données synthétiques et des identifiants de démonstration. Il ne se connecte à aucune banque. Gardez les services sur votre machine et utilisez uniquement des données fictives. En configuration de base, toute personne ayant accès au port local peut agir comme analyste.

## Démarrage avec Docker Compose

Avec Git et Docker Compose v2 installés, exécutez les commandes suivantes dans un terminal. Sous Windows, démarrez Docker Desktop en mode conteneurs Linux. Le service de scoring cible Linux x86-64 sur CPU.

```bash
git clone https://github.com/Mohasnaoui/FinGuard.git
cd FinGuard
docker compose up --build -d
docker compose ps -a
docker compose logs simulator
```

1. Ouvrir [FinGuard](http://localhost:8088). Attendre les onze opérations. Le simulateur se termine avec le code 0 après l’initialisation. L’écran se rafraîchit toutes les quatre secondes. Les comptes sont exprimés en dirhams, l’API en centimes. Consulter aussi [les métriques du modèle](http://localhost:8088/model).
2. Utiliser **Arreter.cmd** ou `docker compose stop` pour arrêter la version de base. Les données restent dans le volume PostgreSQL. `docker compose up -d` relance la démo avec les mêmes identifiants sans répéter les débits.

Si le port 8088 est occupé, copier `.env.example` vers `.env`, modifier WEB_PORT et ouvrir manuellement le nouveau port. L’option SSO utilise les ports fixes 8088 et 8180. Sur une machine limitée, conserver la version de base. La carte graphique n’intervient pas.

## Démonstration en trois minutes

1. Dans **Supervision**, chercher « Mohamed ». Comparer les deux paiements WEB de 20 000 DH. À l’initialisation, Pixel Store est autorisé, Nova Market part en vérification. L’un et l’autre ont réussi l’authentification. La fréquence diffère aussi légèrement car les achats sont successifs.
2. Ouvrir Nova Market. Le montant vaut cent fois l’habitude initiale de Mohamed. Le commerçant a quatre signalements fictifs. Déplier **Explication du modèle** pour lire les contributions SHAP. Le score de 59 sur 100 reste sous le seuil du modèle, mais la règle sur les signalements suffit.
3. Dans **Comptes**, noter le solde. Dans **Investigations**, saisir une justification et confirmer la fraude. Le dossier sort de la file sans débit. Sur un deuxième dossier, autoriser le paiement et vérifier la variation du solde. Ces décisions modifient durablement les données locales.
4. Simuler un virement de 100 DH entre deux comptes. Comparer leurs soldes. Si la règle de fréquence se déclenche, traiter le dossier ou attendre une minute avant le prochain essai. Un refus d’authentification se teste en décochant la case correspondante.
5. Pour un flux automatique, régler INTERVAL à 12 dans `.env`, puis exécuter `docker compose up -d simulator`. La valeur est en secondes. Revenir à 0 et relancer le service pour arrêter le flux. Les comptes peuvent s’épuiser.

## Architecture

```mermaid
flowchart TD
  U[React et Nginx] --> B[Spring Boot]
  S[Simulateur] --> B
  B --> X[FastAPI et XGBoost]
  B --> P[(PostgreSQL)]
  P --> O[Publication des événements]
  O --> K[Kafka]
  K --> C[Consommateur]
  C --> R[Redis et Neo4j]
  C --> L[Bronze]
  L --> F[Spark Structured Streaming]
  F --> M[Silver et Gold dans MinIO]
  A[Airflow] --> X
```

Le cœur utilise cinq services Compose dont un simulateur ponctuel. Les comptes, les paiements et les investigations partagent une transaction SQL. Ce choix permet d’annuler ensemble une écriture et un débit. Le service de scoring est indépendant. Kafka, Spark, Redis et Neo4j sont facultatifs et ne bloquent pas l’autorisation. Leurs projections ne sont pas consultées en direct par le moteur.

| Besoin | Point d’entrée |
|---|---|
| Lire le code bancaire | [Bank.java](backend/src/main/java/fg/Bank.java), [Risk.java](backend/src/main/java/fg/Risk.java), [schéma PostgreSQL](backend/src/main/resources/schema.sql) |
| Comprendre l’IA | [Génération et entraînement](ml/model.py), [scoring et explications](ml/main.py) |
| Modifier la démo | [Simulateur](simulator/demo.py), [interface React](frontend/src/app.tsx) |
| Comprendre les contrats de l’API | [Guide technique](docs/TECHNIQUE.md) |
| Activer les services supplémentaires | [Exploitation](docs/EXPLOITATION.md) |
| Vérifier les résultats et connaître les limites | [Contrôles](docs/VALIDATION.md) |

## Diagnostic rapide

```powershell
docker compose config --quiet
docker compose ps -a
docker compose logs --tail 80 bank ml postgres web simulator
```

Un code 502 pendant le démarrage peut indiquer que Java charge encore ses dépendances. Si le tableau reste vide après le démarrage, vérifier les journaux puis relancer `docker compose run --rm simulator`. Si le modèle est arrêté, examiner `docker compose logs ml`, puis utiliser `docker compose start ml`. Conserver le même mot de passe PostgreSQL après l’initialisation du volume. Ne jamais supprimer un volume pour régler un simple problème de port.
