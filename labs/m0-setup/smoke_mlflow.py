
import os
import tempfile
from pathlib import Path

import mlflow


def main():
    mlflow.set_tracking_uri(
        os.environ["MLFLOW_TRACKING_URI"]
    )

    mlflow.set_experiment("smoke-test")

    with mlflow.start_run(run_name="hello-mlops"):
        mlflow.log_metric("accuracy", 0.42)

        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "hello.txt"
            file_path.write_text(
                "Hello MLOps! Lab 0 smoke test.\n",
                encoding="utf-8",
            )

            mlflow.log_artifact(str(file_path))

        print("Run MLflow créé avec succès.")
        print("Métrique : accuracy = 0.42")
        print("Artefact : hello.txt")


if __name__ == "__main__":
    main()
