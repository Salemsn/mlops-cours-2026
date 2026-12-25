# Benchmark de latence — german-credit, modèle v8

1000 appels par backend, après 10 appels de chauffe · x86_64 · Python 3.12.16

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 3.399 | 3.907 | 4.553 |
| onnx_python | 0.075 | 0.103 | 0.132 |
| onnx_batch_100 | 0.276 | 0.316 | 0.404 |

Accélération ONNX vs scikit-learn (P50, 1 ligne) : x45.3
