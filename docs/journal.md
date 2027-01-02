# Journal de bord du binôme

<!--
Mode d'emploi (à garder en tête du fichier) :
- Une entrée par séance (et par session de travail importante hors séance), la plus récente en bas.
- 3 à 5 lignes : qui a piloté, ce qui a été fait, ce qui a bloqué ou ce qui a été appris,
  la prochaine étape. Pas de roman : c'est un outil de pilotage, pas un rapport.
- Titre d'entrée au format exact « ## S<n> — AAAA-MM-JJ — <sujet> » (date réelle) :
  le pré-contrôle de rendu (make check-m10) compte les entrées datées.
- Liez les PR, issues et ADR (#12, docs/adr/0003-...). Les problèmes non résolus restent
  visibles : c'est précisément ce qui aide l'enseignant à vous débloquer.
- L'entrée d'exemple ci-dessous (date AAAA-MM-JJ) n'est pas comptée ; supprimez-la
  quand vous aurez écrit la vôtre.
-->

**Binôme :** @Salemsn (Salem Snoussi), @meryemraboudi (Meriem Raboudi)
**Repo :** https://github.com/Salemsn/mlops-cours-2026 (option A : repo commun)
**Dataset :** german-credit (fil rouge)
**Extensions :** [À compléter à la S8 : @pseudo-1 → ext/<nom> · @pseudo-2 → ext/<nom>]

<!-- Vos entrées commencent ici. Modèle :

## S1 — AAAA-MM-JJ — Lab 0 : setup

- **Pilote / copilote :**
- **Fait :**
- **Bloqué / appris :**
- **Prochaine étape :**

-->

## S4 — 2027-01-02 — Lab 2 : rejeu sur le cluster de Meriem

- **Pilote / copilote :** @meryemraboudi (rejeu) / @Salemsn (auteur du Lab 2, #4)
- **Fait :** Kubeflow Pipelines et Airflow installés ; image `scoring-pipeline:1.2.0` construite ; 2 runs KFP et 1 run `scoring_dag` réussis ; `check-m2` à 19/19.
- **Bloqué / appris :** `make pf` s'arrêtait lui-même (`pkill -f`, corrigé) ; MLflow sans DNS après redémarrage (CoreDNS relancé) ; WSL passé de 7,6 à 10 Go ; `check.sh` figé, relancé avec `</dev/null`.
- **Prochaine étape :** faire relire la PR par Salem, puis rejouer le Lab 3.

## S5 — 2027-01-02 — Lab 3 : rejeu sur le cluster de Meriem

- **Pilote / copilote :** @meryemraboudi (rejeu) / @Salemsn (auteur du Lab 3, #5)
- **Fait :** 3 gates testés en local, puis sur Kubeflow ; `scoring-bad-data-test` bloqué par `validate-data`, `scoring-drift-demo` réussi ; rapports HTML récupérés ; `check-m3` à 20/20.
- **Bloqué / appris :** une clientèle qui a changé respecte le contrat de données mais échoue au contrôle de drift ; la p-value seule signalait 2 colonnes sans drift simulé, d'où l'usage du PSI.
- **Prochaine étape :** rejouer le Lab 4 (packaging).

## S6 — 2027-01-02 — Lab 4 : rejeu sur le poste de Meriem

- **Pilote / copilote :** @meryemraboudi (rejeu) / @Salemsn (auteur du Lab 4, #7)
- **Fait :** images `scoring-api` construites : naïve 1,55 Go, BentoML 980 Mo, optimisée 300 Mo ; `1.0.0` poussée dans le registry local ; pickle piégé détecté par ModelScan ; `check-m4` à 16/16.
- **Bloqué / appris :** `save_model.py` et `make_pickles.py` demandent la version 8 du modèle, propre au registre de Salem : exécutés avec mon champion, après comparaison de ses prédictions avec l'ONNX.
- **Prochaine étape :** rejouer le Lab 5 (serving).

## S7 — 2027-01-02 — Lab 5 : rejeu sur le cluster de Meriem

- **Pilote / copilote :** @meryemraboudi (rejeu) / @Salemsn (auteur du Lab 5, #8)
- **Fait :** KServe installé, `scoring-api` déployée de 0 à 5 pods ; canary 2.0.0 à 10 % (180/20 sur 200 requêtes), puis promue à 100 % ; `check-m5` à 14/14.
- **Bloqué / appris :** `make kserve` s'arrêtait sur un template LLM refusé par KServe 0.21.0 (script corrigé) ; réveil depuis zéro pod en 8,0 s, contre 0,013 s à chaud.
- **Prochaine étape :** relire la PR du Lab 6 de Salem.
