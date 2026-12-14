# Modellserver / Model servers

Starte den gewünschten Modellserver mit einem Modell, dessen Chat-Template Funktionsaufrufe unterstützt. Die Ports sind Beispiele. Ermittle die genaue Modell-ID mit `curl http://127.0.0.1:8010/v1/models`, nachdem AgentBridge gestartet ist.

Start a server with a model and chat template that support function calling. The ports are examples. After starting AgentBridge, get the exact model ID from `curl http://127.0.0.1:8010/v1/models`.

| Backend | Beispiel / Example `--backend` |
| --- | --- |
| oMLX | `http://127.0.0.1:8000/v1` |
| Ollama | `http://127.0.0.1:11434/v1` |
| LM Studio | `http://127.0.0.1:1234/v1` |
| llama.cpp (`llama-server`) | `http://127.0.0.1:8080/v1` |

Für Hermes den benutzerdefinierten OpenAI-kompatiblen Anbieter mit Basis-URL `http://127.0.0.1:8010/v1` und der exakten Modell-ID verwenden. Falls der Modellserver einen Schlüssel verlangt, `KISIERT_BACKEND_API_KEY` in der Umgebung von AgentBridge setzen.

In Hermes, use the custom OpenAI-compatible provider with base URL `http://127.0.0.1:8010/v1` and the exact model ID. If the model server requires a key, set `KISIERT_BACKEND_API_KEY` in AgentBridge's environment.

## Benchmark

```sh
python benchmarks/run.py --backend http://127.0.0.1:8000/v1 \
  --model MODEL_ID --label 'server version / quantization' --runs 10
```

Der Benchmark vergleicht dieselben synthetischen Anfragen direkt und über die Bridge. Jeder Pfad erhält einen Aufwärmaufruf. Die Reihenfolge wechselt pro Durchlauf. Berichtet werden exakte Treffer und die Medianlatenz erfolgreicher Anfragen. HTTP-Fehler und falsche Argumentwerte sind eigene Ergebnisse. Für Vergleichbarkeit Serverversion, Quantisierung und Bridge-Retry-Konfiguration angeben.

The benchmark compares the same synthetic tool request directly and through the bridge. Each route gets a warm-up request and the order alternates. The report includes exact matches and median latency for successful requests. HTTP failures and incorrect values have separate outcomes. Record the server version, quantization and bridge retry configuration alongside results.

Integration status: setup instructions only. No real model runs have been recorded for these backends yet.
