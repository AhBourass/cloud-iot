# Cloud-IoT : Infrastructure DevOps CI/CD

![CI](https://github.com/AhBourass/cloud-iot/actions/workflows/ci.yml/badge.svg)

Chaîne IoT de bout en bout : un boîtier publie des mesures en MQTT, une API les valide
et les stocke dans une base de séries temporelles, et une stack de supervision permet de
visualiser à la fois les données et la santé du système. Le tout est conteneurisé et
vérifié automatiquement par une pipeline CI/CD.

Projet académique, 2026.

## Architecture

```
 Boîtier / simulateur ──MQTT 1883──► Mosquitto ──subscribe──► API FastAPI ──HTTP 8086──► InfluxDB
                                                                  │                         │
                                                         GET /metrics (pull)                │
                                                                  ▼                         │
                                                             Prometheus ────────┐           │
                                                                                ▼           ▼
                                                                              Grafana (2 datasources)
```

Deux plans distincts :
- **Plan données** : boîtier, Mosquitto, API, InfluxDB (mesures métier : température, humidité).
- **Plan supervision** : API, Prometheus, Grafana (santé du service, nombre de messages, erreurs).

## Stack

| Brique | Rôle |
|--------|------|
| Mosquitto 2 | Broker MQTT (publish/subscribe) |
| FastAPI (Python 3.12) | Ingestion MQTT, API REST, endpoint `/metrics` |
| InfluxDB 2.7 | Stockage des séries temporelles (rétention 30 jours) |
| Prometheus | Collecte des métriques (modèle pull, API toutes les 5 s) |
| Grafana | Dashboards (sources Prometheus et InfluxDB provisionnées) |
| Docker Compose | Orchestration, réseau privé, volumes, healthchecks |
| GitHub Actions | CI : flake8, pytest, build Docker, scan Trivy |

## Démarrage rapide

Prérequis : Docker et Docker Compose v2.

```bash
git clone https://github.com/AhBourass/cloud-iot.git
cd cloud-iot
cp .env.example .env        # PowerShell : Copy-Item .env.example .env
docker compose up -d --build
docker compose ps           # vérifier les services actifs
```

Pensez à modifier les valeurs de `.env` (mots de passe, token) avant tout usage réel.

## Services et ports

| Service | URL / port |
|---------|-----------|
| Mosquitto | `localhost:1883` (MQTT) |
| API (Swagger) | http://localhost:8000/docs |
| InfluxDB | http://localhost:8086 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |

## Tester la chaîne

Au premier démarrage, `mqtt-init` crée les comptes API et boîtier dans le volume
`mosquitto_auth`, puis se termine avec le code 0. Si le fichier existe déjà, il est conservé.
Les identifiants MQTT du fichier `.env` doivent alors correspondre aux comptes existants.

Pour simuler trois boîtiers qui publient toutes les cinq secondes, exécuter dans PowerShell

```powershell
docker compose --profile demo up -d --build
docker compose logs --tail 10 simulator
# Depuis Windows avec Python 3, vérifier les trois flux pendant 20 s maximum
py scripts/check_demo.py
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/devices/esp32-01/readings
```

Après les premières publications, ouvrir [le tableau de bord Grafana](http://localhost:3000/d/cloud-iot-demo).
Les trois courbes de température et d’humidité permettent de comparer les boîtiers.
Ouvrir [Infrastructure](http://localhost:3000/d/cloud-iot-ops) pour le débit et la latence.
Pour arrêter uniquement la simulation, exécuter `docker compose --profile demo stop simulator`.

Le topic par défaut est `devices/<id>/telemetry`. L’identifiant contient de 1 à 64 caractères
(lettres ASCII, chiffres, tiret ou tiret bas). MQTT et HTTP exigent exactement deux nombres JSON
sans guillemets, `temperature` de −50 à 100 °C et `humidity` de 0 à 100 %, bornes incluses.
Les booléens et les champs supplémentaires sont refusés. Une valeur valide peut être anormale
pour la pièce surveillée.

Un message invalide (`{"temperature":500}`) est rejeté, journalisé, et compté dans la métrique
`mqtt_messages_received_total{status="invalid_payload"}`.

## Jumeau numérique 3D

Depuis la racine du dépôt, lancer `docker compose --profile demo up -d --build`, puis ouvrir
[CloudTwin](http://localhost:8080) dans un navigateur compatible WebGL 2. Le modèle et le
moteur Three.js sont fournis localement. Le port 8080 est réservé à la machine hôte.
Le service de démonstration permet de modifier la simulation sans authentification.
Ne pas le publier sur Internet.

Faire pivoter la vue par glissement, zoomer avec la molette et cliquer sur une salle
ou son nom. Vue d’ensemble réinitialise la caméra. Les sélecteurs pilotent les mêmes
scénarios que la ligne de commande. La commande change les conditions simulées.
Les indicateurs dépendent des relevés reçus et des alertes, indépendamment de la commande.

Toutes les cinq secondes, le navigateur demande /state au simulateur. Celui-ci lit
/rooms sur l’API et /api/v1/alerts sur Prometheus. Vert indique une valeur normale,
orange une anomalie ou une alerte en attente, rouge une alerte confirmée et gris des
mesures indisponibles sans alerte. Un tiret remplace les valeurs périmées.

### Démo guidée · 105 secondes

Passer en plein écran et cliquer sur **Démo guidée** pour exécuter les scénarios
sur les capteurs du profil demo. Le bouton de réinitialisation interrompt la séquence.

| Temps | Action du simulateur |
|---|---|
| 0 s | Panne du refroidissement des serveurs |
| 12 s | Humidité élevée au laboratoire |
| 24 s | Interruption du signal des équipements |
| 62 s | Retour des trois consignes à la normale |
| 105 s | Fin du mode guidé et réactivation des commandes individuelles |

Le simulateur pilote la séquence même si la page est fermée. Les alertes suivent les
données réelles de Prometheus et peuvent se décaler par rapport à ces actions. Les
points animés symbolisent la disponibilité de mesures récentes. Cliquer sur une salle
pour isoler son modèle et examiner les écarts sur ordinateur.

Les mini-graphiques montrent les cinq dernières minutes de mesures disponibles avec
une échelle verticale indépendante. Ouvrir le journal pour exporter les 250 dernières
transitions observées dans cet onglet (CSV horodaté en UTC). Le journal de session
disparaît au rechargement. L’historique de mesures reste dans InfluxDB.

### Démonstration orale

1. Montrer les trois salles au repos et les dernières valeurs de chaque capteur.
2. Sélectionner Surchauffe pour les serveurs, Humidité élevée au laboratoire et
   Déconnexion dans la salle des équipements. Comparer les relevés à Grafana.
3. Montrer la transition orange puis rouge et les règles dans Prometheus.
4. Rétablir les trois salles. Attendre le retour des valeurs normales.
5. Tester Capteur défectueux séparément. Montrer le rejet de 500 °C dans les
   métriques, puis rétablir les salles. Expliquer la différence entre absence
   de données valides et absence de transmission.

### Modifier la scène

Ouvrir `twin/facility.blend` dans Blender. Conserver les parents server, lab, equipment
et les objets sensor_server, sensor_lab et sensor_equipment. Exporter en glTF binaire
vers `web/facility.glb`. Le script `twin/build.py` reconstruit le modèle d’origine
dans son dossier et remplace le fichier Blender. Sauvegarder les modifications avant
de le relancer dans une instance séparée de Blender en arrière-plan.

Le code de la vue se trouve dans `twin/viewer.js`. Pour reconstruire le fichier livré,
exécuter depuis la racine avec Node.js dans un environnement de développement.

```powershell
npm install --no-save --package-lock=false three@0.180.0 esbuild@0.25.12
npx esbuild twin/viewer.js --bundle --minify --outfile=web/viewer.js
```

## Simulation des salles

| Salle | Capteur virtuel | Température (°C) | Humidité (%) |
|---|---|---|---|
| server | esp32-01 | 18–24 | 35–55 |
| lab | arduino-01 | 20–27 | 40–65 |
| equipment | esp32-02 | 22–30 | 35–60 |

Ces plages servent à la démonstration. Toutes les cinq secondes, le modèle réduit de 32 %
l’écart à la cible et ajoute une petite variation. Le temps est accéléré.

Dans PowerShell, exécuter les commandes une par une depuis le dossier du projet.
Observer [les mesures des trois salles](http://localhost:8000/rooms) entre les étapes.

```powershell
docker compose exec simulator python -m scripts.simulate_device server heat
docker compose exec simulator python -m scripts.simulate_device lab humidity
docker compose exec simulator python -m scripts.simulate_device equipment offline
docker compose exec simulator python -m scripts.simulate_device status
docker compose exec simulator python -m scripts.simulate_device all normal
```

Chaque salle accepte un seul scénario à la fois. heat vise 45 °C, humidity vise 90 %,
offline suspend les envois et fault envoie 500 °C pour tester le rejet par l’API.
normal rétablit progressivement les valeurs. Les commandes sont temporaires et locales
au conteneur. Un redémarrage du simulateur réinitialise les scénarios.

GET /rooms affiche la dernière mesure valide sur 24 h. normal et out_of_range indiquent
si elle respecte les plages. stale indique au moins 15 secondes sans nouvelle mesure
valide, no_data une absence de mesure sur 24 h. Une donnée ancienne ne prouve pas
que le capteur est déconnecté. Les modes demandés sont visibles avec status.
Le contrôle check_demo.py suppose que les trois capteurs publient des valeurs valides.

Voir [la feuille de route](TODO.md) pour le jumeau numérique 3D.

## Supervision et alertes locales

Le tableau [Salles](http://localhost:3000/d/cloud-iot-demo) affiche les valeurs récentes
et l’historique InfluxDB. Le tableau [Infrastructure](http://localhost:3000/d/cloud-iot-ops)
affiche les connexions, les ressources du processus API, le débit et la latence.
Les deux affichent les alertes Prometheus. Consulter [les règles](http://localhost:9090/alerts)
pour les détails. Aucune notification externe n’est envoyée.

Prometheus collecte /metrics et évalue les règles toutes les cinq secondes.
Les limites viennent de app/rooms.py. Les bornes sont inclusives.

| Condition | Confirmation | Règle |
|---|---|---|
| Température hors plage | 10 s | TemperatureHorsPlage |
| Humidité hors plage | 10 s | HumiditeHorsPlage |
| Mesure absente ou âgée de 15 s au moins, MQTT connecté | 5 s | MesuresAbsentes |
| Échec de collecte des métriques | 10 s | CollecteAPIIndisponible |
| API déconnectée du broker | 10 s | MQTTIndisponible |
| Lecture des salles impossible | 10 s | LectureInfluxIndisponible |

Pour la démo, lancer server heat, lab humidity et equipment offline avec les commandes
ci-dessus. Observer les états pending puis firing. Prévoir environ 30 secondes, car le
simulateur, la collecte et l’évaluation ont chacun leur cycle. Rétablir all normal.
Une règle repasse à inactive lorsque sa condition disparaît. Une mesure trop ancienne
cesse d’alimenter les alertes de température et d’humidité. Vérifier aussi la fraîcheur
et la collecte avant de conclure au rétablissement.

Si le profil demo est arrêté sans source de remplacement, les trois salles seront
signalées sans données. Après modification des règles, relancer docker compose restart prometheus.

## Endpoints de l'API

| Méthode | Route | Rôle |
|---------|-------|------|
| GET | `/live` | L’API répond (200), sans interroger les dépendances |
| GET | `/ready` | Contrôle Docker (200 si MQTT est connecté et InfluxDB répond, sinon 503) |
| GET | `/health` | État de l'API et de ses dépendances (InfluxDB, MQTT) |
| POST | `/devices/{id}/readings` | Ingestion d'une mesure par HTTP |
| GET | `/devices/{id}/readings` | Dernières mesures d'un boîtier |
| GET | `/metrics` | Métriques au format Prometheus |

Topics MQTT : `devices/<device_id>/telemetry` (abonnement `devices/+/telemetry`, QoS 1).

## Tests et qualité

```bash
pip install -r requirements-dev.txt
flake8 app tests scripts
pytest -v
```

Les tests utilisent des mocks : ni broker ni base de données ne sont nécessaires.

## CI/CD

À chaque push sur `main` et à chaque pull request, le workflow `.github/workflows/ci.yml` exécute :

1. **lint-test** : flake8 et pytest sur Python 3.11 et 3.12 (matrice).
2. **docker-scan** (après lint-test) : scan Trivy du dépôt (CVE, secrets, mauvaise configuration),
   build de l'image Docker, puis scan Trivy de l'image. La pipeline échoue sur toute
   vulnérabilité de sévérité HIGH ou CRITICAL pour laquelle un correctif existe.

## Sécurité

- L'API tourne avec un utilisateur non-root dans le conteneur.
- Les secrets sont lus dans `.env`, ignoré par Git (`.env.example` documente les variables).
- Les versions des dépendances et des images sont épinglées.
- Validation stricte des payloads (Pydantic) et des identifiants de boîtier (protection contre
  l'injection dans les requêtes Flux).
- Permissions minimales du workflow CI (`contents: read`).

## Limites connues et pistes d'amélioration

  - Mosquitto est authentifié (`password_file`) mais sans TLS ni ACL par topic : les identifiants
    circulent en clair sur le port 1883.
- Tous les ports sont publiés pour faciliter les tests locaux : en production, un reverse proxy
  avec TLS serait le seul point d'entrée.
- Le client MQTT est intégré à l'API : avec plusieurs réplicas, chaque message serait traité
  plusieurs fois. Piste : un worker d'ingestion séparé ou les shared subscriptions MQTT 5.
- Un seul broker et une seule instance InfluxDB : pas de haute disponibilité.
- Les alertes sont locales, sans envoi de notifications externes.

## Arborescence

```
app/            code de l'API (FastAPI, client MQTT, InfluxDB, métriques)
tests/          tests pytest
mosquitto/      configuration du broker
prometheus/     configuration de la collecte
grafana/        sources et tableau de bord provisionnés
.github/        workflow CI
Dockerfile, docker-compose.yml, requirements*.txt, .env.example
```
