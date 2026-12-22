# Mes notes du cours MLOps


## Reproduire le projet (Lab 1)
- Cloner le repo, puis `make up`, `make pf`, `uv sync` et `source .venv/bin/activate`.
- Identifiants du remote DVC (jamais commités) :
  `dvc remote modify --local storage access_key_id mlops` et
  `dvc remote modify --local storage secret_access_key mlops-lab-secret`.
- Même cluster (remote déjà rempli) : `dvc pull` puis `dvc repro` (tout est « skipping »).
- Autre cluster (remote vide) : `dvc repro` puis `dvc push` ; ne pas commiter le `dvc.lock`
  régénéré (seul le hash du modèle change).

## Correctifs poste WSL (Docker Engine dans Ubuntu)
- `find infra labs -name '*.sh' -exec chmod +x {} +` et `git config core.fileMode false`
- DNS des conteneurs : `"dns":["8.8.8.8","1.1.1.1"]` dans /etc/docker/daemon.json
- `make pf` se tue lui-même (pkill) : lancer les port-forwards à la main (fonction `pf`)
- Chargement des modèles MLflow : `127.0.0.1 s3.storage` dans /etc/hosts
  (le serveur renvoie des URL presigned vers s3.storage:8333), + `generateHosts = false` dans /etc/wsl.conf
