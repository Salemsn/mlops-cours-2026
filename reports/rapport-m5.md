# Rapport — Lab 5 : serving avec KServe

Binôme : Snoussi Salem & Meryem Raboudi · Dataset : `german-credit` · Modèle : `scoring-model` v8 ·
Seuil de décision servi : 0,3182

## 1. Résumé

L'image FastAPI + ONNX Runtime du Lab 4 (`localhost:5001/scoring-api`, 427 Mo) est servie par
l'InferenceService `scoring-model` de KServe en mode Knative, derrière la passerelle Kourier
(NodePort 30080, routage par en-tête `Host: scoring-model-predictor.scoring.example.com`). Le seuil
servi (0,3182) et la version du modèle (v8) sont identiques à ceux du champion dans MLflow.
L'autoscaler Knative (KPA) pilote le service sur le débit : de 0 à 5 pods, cible de 200 req/s par pod.
À la fin du lab, la version **2.0.0** est en production à 100 % après un canary 90/10 ; la révision
1.0.0 (`scoring-model-predictor-00002`) reste disponible pour un retour arrière.

## 2. Benchmark de latence

Sortie de `python serving/locust_report.py` (requêtes `/predict` seulement) :

| Run | Requêtes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|---|
| run_100 | 54839 | 471.4 | 6 | 37 | 150 | 0.00 |
| run_500 | 165264 | 950.2 | 270 | 640 | 1500 | 0.03 |
| run_1000 | 153914 | 885.4 | 870 | 1600 | 2200 | 0.06 |

Point de saturation : le service sature entre 100 et 500 utilisateurs. À 100 utilisateurs, le
débit (471 req/s) correspond à ce que les utilisateurs demandent, avec un P99 de 150 ms. À
500 utilisateurs, le débit plafonne à environ **950 req/s**, avec 5 pods (`maxReplicas`) : le P50
passe de 6 à 270 ms et le P99 dépasse la seconde. À 1 000 utilisateurs, le débit ne progresse plus
(885 req/s) et seule l'attente augmente : P50 × 3, P99 à 2,2 s, et 90 réponses `502 Bad Gateway` de
la passerelle (0,06 %). Le goulot est la machine elle-même : Locust, Kourier et les 5 pods se
partagent les 4 cœurs alloués à WSL2.

## 3. Scale-up observé

| Run | Pods (max observé) | CPU moyen par pod | Temps pour atteindre ce nombre de pods |
|---|---|---|---|
| run_100 | 5 | n.c. (capture prise pendant la descente) | n.c. |
| run_500 | 5 (= maxReplicas) | ≈ 295 m (260 à 332 m) + ≈ 80 m de queue-proxy | n.c. (pods âgés de 84 à 93 s 2 min après le début du run) |
| run_1000 | 5 (= maxReplicas, déjà atteint) | n.c. | 0 s (pods déjà présents) |

À 471 req/s, la cible de 200 req/s par pod (Knative vise 70 %, soit 140) demandait environ
4 pods : l'autoscaler est monté directement au maximum de 5. Pendant le run à 500 utilisateurs,
`DESIREDSCALE = ACTUALSCALE = 5`, et chaque pod utilise environ un tiers de cœur pour 90 à 120 Mio
de mémoire : c'est le plafond `maxReplicas`, et non le CPU des pods, qui limite le débit.

Scale-to-zero : délai observé avant 0 pod : ≈ 110 s (fenêtre de 60 s + délai de 30 s + grâce
Knative) · démarrage à froid (`curl -w`) : 4,1 (second appel : 0,005) s.

## 4. Analyse canary

- Répartition observée sur 200 requêtes : 178 × 1.0.0 / 22 × 2.0.0.
- Le split est cohérent avec 90/10 : la valeur attendue est de 180/20, soit un écart de 2 requêtes.
  Pour 200 tirages à p = 0,1, l'écart-type vaut √(200 × 0,1 × 0,9) ≈ 4,2 : 22 est à 0,5 écart-type
  de la valeur attendue, bien dans l'intervalle normal (12 à 28). Les adresses dédiées confirment
  le routage : `latest-…` répond `2.0.0` (modèle v8) et `prev-…` répond `1.0.0`.
- Décision : **promotion** à 100 %. La v2 sert le même modèle (v8) et le même seuil (0,3182) :
  les prédictions sont identiques. Seule la route `/version` est ajoutée, et aucune erreur n'a été
  observée sur les requêtes routées vers la v2. Après le patch `canaryTrafficPercent: 100`, la
  révision 00003 reçoit 100 % du trafic et `/version` renvoie `2.0.0`.

## 5. Points d'amélioration

- **`maxReplicas`** : le débit plafonne à 5 pods. Sur une vraie infrastructure, augmenter la limite
  (et le nombre de nœuds) permettrait de dépasser 950 req/s. Sur ce poste, cela ne servirait à rien
  sans CPU supplémentaire.
- **Cible de l'autoscaler** : 200 req/s par pod est au-dessus de ce qu'un pod tient à P99 < 200 ms
  sur cette machine. Une cible plus basse (≈ 100 req/s) ou la métrique `concurrency` ferait monter
  les pods plus tôt.
- **Scale-to-zero** : à éviter pour une API de scoring appelée pendant un parcours client. Garder
  `minReplicas: 1` aux heures ouvrées supprime le démarrage à froid.
- **Batching** : regrouper plusieurs demandes par requête (`BATCH_SIZE`) réduirait le coût HTTP par
  prédiction. ONNX Runtime traite 100 lignes en 0,3 ms au Lab 4.
- **Test de charge** : lancer Locust depuis une autre machine (ou en mode distribué) pour ne pas
  partager le CPU avec le service mesuré.
- **Canary** : automatiser la décision (taux d'erreur, latence, distribution des scores) et
  versionner le changement dans Git plutôt que par `kubectl patch` (Labs 6 et 7).
