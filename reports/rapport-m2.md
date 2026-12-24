# Rapport comparatif — Kubeflow Pipelines vs Airflow (Lab 2)

**Binôme :** Snoussi Salem, Meryem Raboudi · **Date :** 23/12/2026 ·
**Machine :** Windows 10 + WSL2 Ubuntu 24.04, Docker Engine 29 dans WSL, 4 vCPU, 11,7 Go RAM alloués à WSL ·
**Dataset :** `german-credit`

## 1. Contexte

Nous avons orchestré le même pipeline de credit scoring en six étapes
(ingest → validate → prepare → train → evaluate → register) avec Kubeflow Pipelines 2.17.2
et Airflow 3.3.2. Le dataset est German Credit (1 000 demandes, cible `credit_risk`, ROC AUC
primaire, seuil de promotion 0,70). Dans les deux cas, chaque étape est un pod du cluster kind
`mlops-lab` qui exécute la même image `localhost:5001/scoring-pipeline:1.0.0` et le même code
`src/` que `dvc repro`. Le serveur MLflow (tracking + registry) et le S3 SeaweedFS sont
partagés : seuls l'orchestration et le transport des artefacts diffèrent.

## 2. Résultats quantitatifs

| Mesure | KFP | Airflow |
|---|---|---|
| Installation de zéro (min) | > 60 (images > 1 Go, coupures réseau, DNS des nœuds à corriger) | ≈ 35 (dont ≈ 30 de téléchargement des images) |
| Temps jusqu'au premier run réussi (min) | ≈ 15 (dont blocage DNS du registry local) | ≈ 18 (UI en IPv6 cassée, bug du KubernetesPodOperator) |
| Durée d'un run complet (min) | 13.0 (dont ≈ 8 min de blocage DNS du registry) | 1,1 |
| Relance avec les mêmes paramètres (min) | 2.0 (3 steps data en cache) | 1,1 (pas de cache : tout est rejoué) |
| Hot-reload : modifier un step et voir le résultat (min) | non chronométré : recompiler + uploader une version (≈ 1) ; nouvelle image si `src/` change | non chronométré : DAG rechargé en ≤ 0,5 ; nouvelle image si `src/` change |
| Lignes de code propres à l'orchestrateur | 284 (`components.py` 194 + `scoring_pipeline.py` 90) | 71 (`scoring_dag.py`) |
| Mémoire consommée par l'outil (Go, `docker stats`) | ≈ 5.4 (cluster kind entier : KFP + MLflow + S3) | ≈ 2.1 (conteneurs Airflow) |

## 3. Analyse qualitative

### Developer experience

KFP demande plus de code (composants typés `Input`/`Output`, compilation en YAML, upload),
mais ce code apporte beaucoup : le test local `kfp.local` exécute tout le pipeline en 30 s sans
cluster, et les artefacts circulent entre les steps sans que nous écrivions une ligne de S3.
Le DAG Airflow est plus court et se recharge seul, mais il ne transporte aucun fichier : il
faut un dossier de travail S3 par run (`pipelines/stage.py --workspace`) et XCom pour les
petites valeurs.

### Scaling

Les deux outils lancent un pod par étape dans le même cluster, avec des limites mémoire
déclarées (`set_memory_limit` pour KFP, `container_resources` pour Airflow). Le cache de KFP
est un vrai gain : la relance n'exécute que train, evaluate et register. Airflow n'a pas
d'équivalent natif et rejoue tout. En contrepartie, la plateforme KFP est lourde (14 pods
permanents) ; Airflow en Docker Compose est plus léger à côté du cluster.

### Debugging

KFP affiche le lineage en un clic : l'artefact `raw_data` porte le md5 `24b8e38b…`, identique
à `dvc.lock`, et chaque métrique est reliée à son run. Dans Airflow, une task `evaluate` a
échoué alors que notre code avait réussi : le KubernetesPodOperator a demandé des logs avec
`sinceSeconds=-1` et l'API Kubernetes a répondu 422. Il a fallu comparer le log du pod et le
log de la task pour comprendre que l'erreur venait de l'outil ; un `retries=1` l'a contournée.

## 4. Recommandation

Nous choisirions KFP pour une équipe ML qui itère sur les modèles dans Kubernetes : artefacts
typés, cache, lineage et intégration MLflow justifient le coût d'installation, à condition
d'avoir un cluster dimensionné et une équipe capable de l'opérer. Airflow convient mieux quand
l'organisation l'utilise déjà pour ses flux de données et que le ML n'est qu'une étape parmi
d'autres, à condition d'accepter de gérer soi-même le stockage intermédiaire et l'absence de
cache.

## 5. Limites de la comparaison

Nos mesures viennent d'un seul poste, sous WSL2, avec une connexion lente et instable : les
temps d'installation reflètent surtout le réseau et les correctifs DNS, pas les outils. Nous
n'avons testé ni KFP sur un vrai cluster managé (GKE, EKS), ni le KubernetesExecutor
d'Airflow, ni le parallélisme de plusieurs entraînements, ni une charge réelle (gros dataset,
nombreux runs simultanés). Le hot-reload n'a pas été chronométré, et un pipeline de six étapes
ne montre pas le comportement des deux outils à grande échelle.
