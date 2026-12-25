# Rapport — Lab 4 : packaging du modèle

Binôme : Snoussi Salem, Meryem Raboudi · Dataset : `german-credit` · Modèle : `scoring-model` v 8
(alias `@champion`, pipeline ColumnTransformer → LogisticRegression, seuil de décision 0,318)

## 1. Comparatif des tailles

Tailles affichées par `docker images` (Docker Engine 29, stockage containerd, sous WSL2) ;
vulnérabilités comptées par Trivy 0.75.0 (`--severity HIGH,CRITICAL`).

| Image | Taille | CVE HIGH + CRITICAL |
|---|---|---|
| `scoring-api:naive` | 2,19 Go | 423 (HIGH 416, CRITICAL 7) |
| `scoring-api:optimized` | 427 Mo (536 Mo avant nettoyage) | 53 (HIGH 53, CRITICAL 0) |
| `scoring-api:bentoml` | 1,41 Go | 178 (HIGH 174, CRITICAL 4) |

L'image optimisée est 5 fois plus petite que l'image naïve et porte 8 fois moins de
vulnérabilités, sans aucune CRITICAL. Elle tourne en utilisateur non-root (`uid=10001(ml)`),
déclare un `HEALTHCHECK` (état `healthy`) et répond la même prédiction que l'API lancée en local.

## 2. Comparatif des latences

Tableau de `reports/benchmark.md` : 1 000 appels par backend, Windows 10 + WSL2 Ubuntu 24.04,
4 vCPU.

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 3,399 | 3,907 | 4,553 |
| onnx_python | 0,075 | 0,103 | 0,132 |
| onnx_batch_100 | 0,276 | 0,316 | 0,404 |

ONNX est 45 fois plus rapide que scikit-learn sur une ligne (P50). En lot de 100 lignes, le
coût tombe à moins de 3 µs par demande. L'export est fidèle : sur les 200 lignes du jeu de test,
l'écart maximal de probabilité est de 8,7·10⁻⁸ et la décision est identique dans 100 % des cas.

## 3. Interprétation

- **Pourquoi l'image optimisée est-elle plus petite ?** Elle part de `python:3.12-slim` au lieu
  d'une image Python complète, et le build multi-stage n'embarque que les dépendances installées
  (`/deps`), sans compilateur ni cache pip ; les dossiers `tests/`, les `__pycache__` et les fichiers `.pyi` des dépendances sont supprimés dans le builder, ce qui a fait passer l’image de 536 à 427 Mo. Surtout, l'image ne contient que le runtime ONNX,
  FastAPI et pandas : ni MLflow, ni scikit-learn, ni le code d'entraînement, ni les données.
  Le `.dockerignore` écarte aussi `.env`, `data/` et `.venv/`, que l'image naïve copie (on y lit
  `.env` avec `docker run --rm scoring-api:naive cat .env`).
- **Pourquoi ONNX est-il plus rapide que scikit-learn ?** Pour une ligne, scikit-learn paie un
  surcoût fixe : validation du DataFrame, sélection des colonnes par leur nom, un appel Python par
  transformateur. ONNX Runtime exécute un graphe compilé en C++, en un seul appel.
- **Que montrent les scans ?** Trivy relie la taille au risque : chaque paquet système ou Python
  embarqué est une surface d'attaque, et l'image la plus petite est aussi la moins vulnérable.
  ModelScan ne signale rien sur `model.onnx` (format de graphe, il n'exécute pas de code au
  chargement), mais classe CRITICAL le pickle piégé, qui appelle `posix.system` dès qu'on
  l'ouvre : charger un pickle revient à exécuter du code arbitraire.

## 4. Choix recommandé

Nous retiendrions `scoring-api:optimized` en production : c'est la plus petite, la moins
vulnérable (aucune CRITICAL), la plus rapide grâce à ONNX, et elle respecte les bonnes pratiques
(non-root, healthcheck, labels de version du modèle). BentoML reste intéressant si l'équipe veut
le batching adaptatif et un format de packaging standard, au prix d'une image presque trois fois
plus lourde et de 178 vulnérabilités HIGH/CRITICAL.

## 5. Pistes d'amélioration

- Quantization INT8 du modèle ONNX pour réduire encore la latence et la taille.
- Image distroless ou `python:3.12-slim` avec mise à jour des paquets Debian pour éliminer les
  53 CVE HIGH restantes, et reconstruction régulière de l'image.
- Bloquer le pipeline CI si Trivy trouve une CRITICAL, et scanner chaque modèle avec ModelScan
  avant de l'enregistrer dans le registry.
- Signer l'image (cosign) et publier un SBOM pour tracer exactement ce qui est déployé.
