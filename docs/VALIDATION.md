# Validation et limites

## Contrôles effectués le 24 décembre 2026

Le cœur a été exécuté directement avec Java 21, Spring Boot 3.5.7, PostgreSQL 17, FastAPI et XGBoost CPU. L’environnement de vérification ne disposait pas du moteur Docker. Les commandes Compose ont validé les configurations de base et combinée. Le lancement des images, le paquet Maven exécutable, Nginx en conteneur et les workflows GitHub Actions restent à valider sur une machine Docker.

| Vérification | Observation |
|---|---|
| Java et TypeScript | Compilation Maven test-compile avec JDK 21, trois tests JUnit réussis, installation npm ci et build Vite réussis |
| Simulateur | 11 opérations, 7 autorisées, 3 en attente, 1 refusée. Le même lot rejoué conserve 11 opérations. |
| Montants identiques | 20 000 DH chez Pixel Store, score 3. Même somme chez Nova Market, score 59 avec contrôle métier. |
| Concurrence | 8 requêtes parallèles avec le même UUID donnent un débit. Deux virements de 50 000 DH contre un solde de 80 000 DH donnent une autorisation et un refus. |
| Révision | Refus sans débit, autorisation unique, deuxième revue rejetée avec 409. |
| Indisponibilité | Après arrêt réel du service ML, l’API place l’opération en vérification sans changer les soldes. |
| Navigateur | Chromium a chargé le build React relié à l’API, simulé un paiement et confirmé une fraude. Vérification du débordement à 390 pixels. Les fichiers ont été servis avec interception locale pendant ce test. |
| Mesures | L’endpoint Prometheus de Spring a répondu. La collecte Grafana reste à tester. |
| Spark | Exécution locale Structured Streaming en mode availableNow sur 14 événements extraits de PostgreSQL. Le dernier état des 13 opérations distinctes donne 7 autorisations, 2 refus et 4 attentes. |
| Options | Kafka, MinIO, Redis, Neo4j, Airflow, Keycloak, OAuth2 Proxy et la chaîne complète ne sont pas validés ensemble. |

## Résultats du modèle synthétique

Le modèle utilise 30 000 lignes d’entraînement générées avec la graine 42. Le jeu de validation indépendant de 8 000 lignes, généré avec la graine 2027, comporte 490 fraudes simulées. Au seuil arrondi de 60 sur 100, le modèle seul a atteint 69,35 % de précision et 26,33 % de rappel. Sa précision moyenne sur les seuils vaut 0,520. Les deux cas de contrôle ont vérifié la reconstruction de la sortie par SHAP.

**Le rappel est faible.** Ce modèle manque environ trois fraudes synthétiques sur quatre au seuil choisi. Les règles métier peuvent envoyer d’autres dossiers en vérification. Les résultats du modèle seul ne mesurent donc pas le système entier. Les scores ne sont pas des probabilités bancaires calibrées. L’entraînement et la validation reposent sur la même distribution artificielle. Une expérimentation sur de vraies données exigerait un autre protocole. Le candidat de graine 20261224 a été écarté par la comparaison locale.

## Refaire les tests

Les tests d’intégration créent de vrais enregistrements de simulation et exigent une base vide. Utiliser un nom de projet Compose distinct pour chaque exécution. Ces commandes PowerShell isolent les volumes de la démo.

```powershell
$env:COMPOSE_PROJECT_NAME = "fgtest" + (Get-Random)
$env:WEB_PORT = "8098"
$env:API = "http://localhost:8098/api"
docker compose up --build -d --wait --wait-timeout 240 web
docker compose exec -T ml python validate.py
python tests/acceptance.py
docker compose stop ml
python tests/offline.py
docker compose down
Remove-Item Env:COMPOSE_PROJECT_NAME, Env:WEB_PORT, Env:API
```

Cette procédure requiert Python 3 sur l’hôte, sans module supplémentaire. Les volumes de test restent sur la machine après down. Pour les tests Java seuls, lancer `mvn test` depuis backend avec un JDK 21. Le test facultatif `python tests/ui.py` nécessite Playwright et son navigateur Chromium sur une démo jetable initialisée. Il confirme une fraude fictive. Les scripts d’intégration utilisent les assertions Python, donc éviter le mode -O.

La CI principale prévoit le build Docker et les tests du cœur. Le workflow manuel Optional pipeline vérifie la présence de projections et d’objets Bronze, Silver et Gold. Aucun workflow ne publie d’image ou ne déploie d’infrastructure.
