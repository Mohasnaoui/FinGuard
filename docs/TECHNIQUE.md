# Comprendre le moteur bancaire

## Suivre un paiement

Une commande contient un UUID généré par le client. L’API sérialise les tentatives qui portent la même clé avec un verrou consultatif PostgreSQL limité à la transaction. Si le contenu est identique, elle renvoie l’état courant. Une autre somme sous le même UUID produit un conflit HTTP 409. Une collision du hachage peut faire attendre deux clés différentes, mais la comparaison porte toujours sur l’UUID complet.

1. Le contrôleur valide le montant et la destination. Le compte source et le bénéficiaire d’un virement sont verrouillés par ordre croissant avec FOR UPDATE. Cet ordre évite l’inversion des verrous entre A → B et B → A.
2. Un échec d’authentification, un solde insuffisant ou le dépassement du plafond pédagogique de 100 000 DH entraîne un refus sans score. La case d’authentification est une entrée simulée. Un client réel ne devrait jamais pouvoir déclarer lui-même cette information.
3. Le moteur calcule la médiane des opérations autorisées sur 30 jours, tous canaux confondus. Avant dix observations, il utilise une référence initiale par client. La fréquence compte toutes les tentatives précédentes de la dernière minute. Les signalements additionnent l’historique fictif et le nombre de clients distincts ayant une fraude confirmée chez ce commerçant.
4. FastAPI reçoit quatre valeurs numériques. XGBoost retourne un score, une version et les contributions TreeSHAP. Le modèle utilise les mêmes variables dans tous les canaux. Le canal est enregistré pour les analyses. La ville du profil est informative.
5. Le paiement part en vérification si le score arrondi atteint 60, si au moins deux signalements existent, si cinq tentatives ont déjà eu lieu en une minute, ou si le montant atteint huit fois l’habitude sur un nouvel appareil. Un montant élevé isolé ne constitue pas un refus automatique.
6. Une opération autorisée génère un débit et, pour un virement interne, un crédit égal. Les achats et retraits correspondent à des sorties externes sans compte de contrepartie modélisé. Le registre est donc simplifié. Une opération en attente ne réserve aucun fonds. Une autorisation manuelle revérifie le solde sous verrou. Le premier verdict valide clôt le dossier.
7. Le déclencheur SQL ajoute un événement à la table events dans la même transaction. Au rollback, les écritures et l’événement disparaissent ensemble. Le champ sent est géré ensuite par le diffuseur. Cette approche s’appelle transactional outbox.

## Rejouer un cas depuis PowerShell

Le serveur de base écoute derrière Nginx. L’option de connexion Keycloak modifie le parcours et exige une session de navigateur.

```powershell
$api = "http://localhost:8088/api"
$payload = @{
  id = [guid]::NewGuid().ToString()
  source = 1
  merchant = 3
  amount = 2000000
  channel = "WEB"
  authenticated = $true
  newDevice = $false
} | ConvertTo-Json
$op = Invoke-RestMethod "$api/operations" -Method Post -Body $payload -ContentType "application/json"
$op
$op.inputs | ConvertFrom-Json
Invoke-RestMethod "$api/operations/$($op.id)"
```

Pour enregistrer un verdict de fraude sur ce dossier de test, exécuter ensuite la commande suivante.

```powershell
$body = @{fraud=$true; note="Contestation confirmee dans le simulateur"} | ConvertTo-Json
Invoke-RestMethod "$api/operations/$($op.id)/review" -Method Post -ContentType "application/json" -Body $body
```

| Méthode | Chemin | Convention |
|---|---|---|
| GET | /api/state | Comptes, commerçants, indicateurs globaux, 500 opérations récentes et tous les dossiers ouverts |
| POST | /api/operations | WEB, POS et ATM utilisent merchant. TRANSFER utilise target à la place de merchant. Montant entier en centimes de 1 à 50 000 000. |
| GET | /api/operations/{id} | Détail, score, motifs et variables figées à la décision |
| POST | /api/operations/{id}/review | fraud vrai pour refuser, faux pour autoriser et débiter. Note obligatoire de 1 à 240 caractères. |
| GET | /model | Métriques de la validation synthétique du modèle actif |

Les refus bancaires sont des réponses HTTP 200 avec le statut DECLINED. Les erreurs de requête donnent 400, les opérations inconnues 404 et les conflits 409.

## Trois questions de soutenance

**Pourquoi garder le scoring synchrone ?** L’utilisateur attend une décision. Le délai réseau est borné à 500 ms pour la connexion et 900 ms pour la lecture. Si le service est indisponible, le paiement passe en REVIEW. Le verrou du compte est conservé pendant cet appel, ce qui limite le débit sur les comptes très actifs. Pour monter en charge, on pourrait calculer les caractéristiques avant le verrou et vérifier la version du compte à la validation.

**Pourquoi le score peut-il être inférieur à 60 et le paiement suspendu ?** La règle du commerçant est indépendante du modèle. Dans le cas à 20 000 DH, les quatre signalements suffisent. Les explications SHAP portent sur le score brut du modèle, tandis que le champ reasons décrit les indicateurs et règles du moteur. La somme de la base et des contributions, passée dans une sigmoïde, reconstitue le score avant arrondi. Aucune contribution ne prouve une fraude.

**Pourquoi ne pas entraîner directement sur les dossiers vérifiés ?** Les analystes voient surtout les cas suspects. Apprendre uniquement sur ces dossiers crée un biais de sélection et laisse invisibles les fraudes manquées. À terme, il faudrait des étiquettes fiables obtenues après coup, une séparation temporelle et un suivi des dérives. Les données futures ne doivent pas entrer dans les variables d’une ancienne décision.
