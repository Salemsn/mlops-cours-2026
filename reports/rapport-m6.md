# Rapport — Lab 6 : CI/CD/CT de bout en bout

Binôme : Snoussi Salem (@Salemsn) & Meryem Raboudi (@meryemraboudi) · Fork : `Salemsn/mlops-cours-2026` ·
Dataset : `german-credit` · Image en prod à la fin du lab : `ghcr.io/salemsn/mlops-cours-2026/scoring-api:2.1.8` ·
`@champion` : v10

## 1. Architecture

```text
                    git push / fusion de PR (humain)      commits "ct:" et "gitops(prod):" (bot CT)
                                   │                                      │
                                   ▼                                      │
┌──────────────────── GitHub (dépôt public Salemsn/mlops-cours-2026) ◄─────┘
│   main : code + packaging/model/ (ONNX) + k8s/overlays/{staging,prod}
│        │ déclenche
│        ▼
│   GitHub Actions « CI scoring » : ruff + pytest ─► build + test de fumée ─► push GHCR
│        │                                                     │
│        │ pousse le commit gitops(staging) (newTag)           ▼
│        └────────────────────────────────► main        ghcr.io/salemsn/.../scoring-api:2.1.N (public)
└──────────────────────────────────────────────────────────────────────────────────────────────
           ▲ Argo CD TIRE Git toutes les 60 s                      ▲ les nœuds kind TIRENT l'image
           │                                                       │
┌──────────┴────────── cluster kind « mlops-lab » (poste WSL2) ────┴────────────────────────────┐
│ Argo CD : Application scoring-staging ─► ns scoring-staging (ISVC, scale-to-zero, 0-1 pod)   │
│           Application scoring-prod    ─► ns scoring (ISVC du Lab 5, canaryTrafficPercent)    │
│           auto-sync + prune + selfHeal                                                        │
│ KServe (Knative + Kourier, passerelle localhost:30080)                                        │
│ KFP : expérience scoring-ct, pipeline ct-pipeline (ingest ─► validate ─► prepare ─► train     │
│       ─► evaluate ─► register-challenger ─► promotion-gate)                                   │
│ MLflow : Registry scoring-model (@champion), expérience scoring-drift (lots + rapports)       │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
           ▲ crée le run KFP (API, port-forward 8080)      ▲ lit @champion, exporte l'ONNX
           │                                               │
┌──────────┴────────────── poste (hors cluster) ───────────┴───────────┐
│ Evidently (trigger_ct detect) ─► POST /drift (jeton Bearer)           │
│ Webhook CT (trigger_ct serve, localhost:8095) : décide, lance KFP,    │
│ suit le run, puis gitops.release : commit du modèle, attente CI,      │
│ staging, canary 10 %, analyse naïve, promotion ou rollback            │
└───────────────────────────────────────────────────────────────────────┘
```

Qui pousse, qui tire :
- **GitHub Actions pousse** l'image vers GHCR et le commit `gitops(staging)` vers `main`. La CI n'a
  aucun accès au cluster.
- **Argo CD tire** Git (réconciliation toutes les 60 s ; pas de webhook GitHub → cluster possible
  sur un poste local) et applique les overlays. Les **nœuds tirent** l'image depuis GHCR (package
  public).
- **Le webhook CT pousse** : un run vers l'API KFP, puis des commits vers `main` (modèle, canary,
  promotion) avec les droits Git du poste. Il ne touche jamais au cluster directement.
- **Le pipeline KFP pousse** vers MLflow (challenger, alias `@champion`) ; il ne déploie rien.

## 2. Temps du cycle

Démo de l'étape 9 (bot en mode automatique, dérive `--factor 1.5`). Horodatages : run de dérive
MLflow, run KFP (`created_at` / `finished_at`) et `git log --format='%ci %s'`.

| Étape | Début | Fin | Durée |
|---|---|---|---|
| Dérive détectée → run KFP lancé | 15:06:44 | 15:06:45 | 0 min 01 s |
| Pipeline CT (ingest → gate) | 15:06:45 | 15:10:39 | 3 min 54 s |
| Gate → commit du modèle (export ONNX, bot) | 15:10:39 | 15:10:52 | 0 min 13 s |
| Commit du modèle → image publiée (CI) | 15:10:52 | 15:12:33 | 1 min 41 s |
| Image publiée → staging servi, canary 10 % commité | 15:12:33 | 15:13:57 | 1 min 24 s |
| Canary 10 % → promotion 100 % | 15:13:57 | 15:16:45 | 2 min 48 s |
| **Cycle complet** | 15:06:44 | 15:16:45 | **10 min 01 s** |

Heures locales (Africa/Tunis), le 02/01/2027. Run KFP `9b4b4c95`, image `2.1.8`, modèle v10.

L'étape la plus longue est « Pipeline CT (ingest → gate) » (3 min 54 s). Pour raccourcir le cycle : réutiliser une image de base déjà en cache dans la CI (ou un runner plus proche), ne reconstruire que la couche du modèle, garder le staging chaud (`minReplicas: 1`) pour éviter le démarrage à froid, déclencher Argo CD par webhook au lieu d'attendre la réconciliation de 60 s, et, côté KFP, réactiver le cache des étapes qui ne dépendent pas du lot récent. Sur un vrai modèle, l'entraînement dominerait.

## 3. Gates et décisions

- **Contrat de données (`validate-data`, Lab 3)** : une première tentative avec une dérive
  extrême (`simulate --factor 2` : âges jusqu'à ~150 ans, durées et montants doublés) a été
  **bloquée** : `src.validate_data` a renvoyé le code 1, le run KFP `cd34e8d7` a fini en
  `FAILED`, aucun challenger n'a été enregistré et rien n'est parti en production. Le
  ré-entraînement continu passe par les mêmes gates que le pipeline normal : des données
  aberrantes ne servent jamais à ré-entraîner.
- **Gate de promotion (KFP, `promotion-gate`)** : règles `roc_auc >= 0.7` et coût métier du
  challenger `<=` coût du champion en place. Les deux ré-entraînements réussis ont été **promus** :
  v9 (`previous_champion = 8`, dérive × 1,5, étape 7) puis v10 (`previous_champion = 9`, étape 9).
  Métriques de test des challengers : `roc_auc = 0.8094`, `f1 = 0.5699`, `recall = 0.8833`,
  coût métier `108` (5 × FN + 1 × FP). Elles sont identiques pour v8, v9 et v10 : même
  configuration (`params.yaml`), même jeu de test et même graine (`random_state = 42`) ; le lot
  récent sert au ré-entraînement, et la gate compare challenger et champion sur ces mêmes
  données, ce qui donne au moins l'égalité et donc la promotion.
- **Canary (étape 8, piloté à la main par commits)** : `gitops deploy --env prod --canary 10` →
  sur 200 requêtes, **189 × `2.0.0` / 11 × `2.1.7`** (5,5 % au lieu de 10 % : écart de tirage sur un
  petit échantillon, écart-type ≈ 4,2 requêtes). Décision : promotion (`gitops promote`), puis
  **200 / 200 en `2.1.7`** (modèle v9).
- **Canary (étape 9, bot)** : canary 10 % de `2.1.8`, analyse naïve (50 prédictions sur la route
  `latest-`, aucune erreur tolérée) → **promotion à 100 %**. État final : staging et prod servent
  `{'version': '2.1.8', 'model_version': '10'}` ; `/runs` du webhook :
  `{"run_id": "9b4b4c95…", "state": "SUCCEEDED", "promoted_version": "10", "released": true}`.
- **Auto-réparation (selfHeal)** : `kubectl patch … canaryTrafficPercent: 50` sur la prod à
  14:12:24 → revenu à `100` à 14:12:35 (≈ 10 s) : Argo CD a détecté l'écart avec Git
  (`Synced → OutOfSync`) et l'a annulé (`automated sync`). Toute modification de la prod passe
  par un commit.

## 4. Points d'attention

- **Sécurité du webhook** : il exige un jeton (`Authorization: Bearer`), rangé dans `.env`
  (ignoré par Git, vérifié par `make check-m6`) ; sans jeton → 401, jeton absent côté serveur → 503.
  Il n'écoute que sur `127.0.0.1:8095` : il n'est pas exposé sur le réseau. Il limite aussi les
  abus : un seul ré-entraînement à la fois et 10 minutes minimum entre deux (`COOLDOWN_SECONDS`).
- **Gate humaine ou automatique** : ici tout est automatique (gate de promotion + analyse
  naïve du canary). C'est acceptable pour un TP ; pour un modèle de crédit, une validation humaine
  avant la prod (ou `CT_AUTO_PROMOTE=0`, canary laissé à 10 % jusqu'à l'analyse du Lab 7)
  s'impose : le modèle décide de l'accès au crédit, et la seule métrique technique ne suffit pas.
- **Retour arrière** : trois niveaux, tous par commit. Trafic : `gitops canary 0` (la révision
  précédente reste chaude) ; Registry : `gitops rollback` remet `@champion` sur
  `previous_champion` ; Git : `git revert` du commit de prod, qu'Argo CD applique. L'historique
  `git log -- k8s/overlays/prod` dit qui a changé quoi et quand.
- **Secrets** : le jeton du webhook et les identifiants S3/MLflow sont dans `.env` sur le poste ;
  la CI n'utilise que le `GITHUB_TOKEN` éphémère (écriture des packages et du dépôt) ; aucun
  secret dans Git (vérifié avant de passer le dépôt en public). Le bot pousse avec les droits Git
  personnels du poste : c'est le point le plus sensible.
- **Fragilités rencontrées sur le poste** : certificat du webhook Knative expiré après une
  semaine de cluster éteint (corrigé en recréant le secret `webhook-certs`) ; conflit de nom
  `applications` entre Argo CD et Kubeflow (`kubectl get applications.argoproj.io`) ; port-forward
  KFP qui tombe sous la charge mémoire (Kubeflow + KServe + Argo CD sur 12 Go).

## 5. Différences avec la prod

- **Secrets managés** (External Secrets + Vault ou un gestionnaire cloud) au lieu d'un `.env`
  local ; rotation du jeton du webhook.
- **Bot dans le cluster** avec un jeton Git limité (GitHub App, droits restreints au dépôt et aux
  overlays) au lieu d'un processus sur un poste avec les droits personnels.
- **PR plutôt que commit direct** pour la mise en prod (promotion relue et approuvée), règles
  de protection de `main` (status checks obligatoires).
- **Webhook GitHub → Argo CD** pour une synchronisation immédiate, et Argo CD exposé de façon
  sécurisée (SSO au lieu du compte `admin`).
- **Environnements séparés** : staging et prod sur des clusters distincts, registre d'images
  interne avec scan obligatoire (Trivy au Lab 4) et signature des images.
- **Analyse de canary réelle** (Lab 7) : comparaison des métriques Prometheus (erreurs,
  latence, distribution des scores) au lieu de 50 prédictions sans erreur.
- **Données réellement récentes et étiquetées**, avec le délai d'étiquetage des crédits
  (plusieurs mois), plutôt qu'un lot synthétique ; suivi des métriques métier (taux de défaut,
  coût réel).
- **Audit et reprise** : journal des décisions de promotion, sauvegarde du Registry MLflow et
  du stockage S3, plan de reprise si le cluster est perdu (tout l'état déployé est dans Git).

## 6. Captures d'écran

Jointes à la PR `lab/m6-rapport` :

1. Onglet Actions : run « CI scoring » vert sur `main` (Lint + tests 40 s, Image scoring-api
   1 min 44 s, Déployer en staging 20 s).
2. `kubectl get applications.argoproj.io -n argocd` : `scoring-prod` et `scoring-staging` en
   `Synced` + `Healthy`.
3. Boucle `canary=50 → 100` en ≈ 10 s et événements Argo CD (selfHeal).
4. `gitops status` après le déploiement par `git push` (staging `2.1.4`, prod `2.0.0`).
5. Run KFP `ct-evidently-drift-20270102-143410` réussi, `promotion-gate` (version 9).
6. Logs du run `cd34e8d7` bloqué par `validate-data` (dérive × 2).
7. Canary de l'étape 8 : `PREV 90 / LATEST 10`, 189 / 11 puis 200 / 200 en `2.1.7`.
8. Terminal du webhook pendant le cycle automatique : `SUCCEEDED, nouveau @champion : 10` →
   `ct: scoring-model v10` → `Image 2.1.8 (modèle v10) en staging` → `canary 10%` →
   `2.1.8 promue à 100 %`.
9. `make check-m6` : 17/17 après fusion du rapport.
