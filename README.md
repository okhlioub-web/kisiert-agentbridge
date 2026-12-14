# KIsiert AgentBridge

[English](README.en.md) | Deutsch · [Produktseite](https://okhlioub-web.github.io/kisiert-agentbridge/)

**Lokale KI. Verlässliche Tool-Aufrufe.**

Eine schlanke OpenAI-kompatible Validierungsbrücke zwischen KI-Agenten und lokalen Modellservern. Sie adressiert ein praktisches Problem: Kleine Modelle erzeugen gelegentlich unbekannte Tool-Namen, fehlerhaftes JSON oder Argumente, die nicht zur bereitgestellten Tool-Definition passen.

Status: **0.1.0 – experimentelle Alpha-Version**. Keine produktive Sicherheitsfreigabe.

## Funktionsweise

```mermaid
flowchart LR
    A[KI-Agent] --> B[AgentBridge]
    B --> C[Lokaler Modellserver]
    C --> D{Tool-Aufruf gültig?}
    D -->|Ja| A
    D -->|Nein, Versuch verfügbar| C
    D -->|Nein, Limit erreicht| E[HTTP 502]
```

AgentBridge prüft Tool-Namen, Aufruf-IDs, JSON-Argumente, JSON-Schemata und die gewünschte Tool-Auswahl. Bei einer fehlerhaften Modellantwort wird standardmäßig einmal eine neue Antwort angefordert. Argumente werden nicht heimlich geändert; ein korrigierter Aufruf ist eine neue Modellantwort. Die Bridge führt selbst keine Tools aus.

## Installation

Voraussetzungen: Python ab 3.10 und ein separat gestarteter lokaler Modellserver mit OpenAI-kompatibler API. Im Projektordner:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
kisiert-agentbridge --backend http://127.0.0.1:8000/v1 --port 8010
```

Falls der Modellserver einen API-Schlüssel benötigt, die Umgebungsvariable `KISIERT_BACKEND_API_KEY` lokal setzen. Niemals Schlüssel in Git speichern. Der Schlüssel des eingehenden Clients wird nicht weitergeleitet.

## Erste Prüfung

```bash
curl http://127.0.0.1:8010/health
curl http://127.0.0.1:8010/v1/models
```

Erster Befehl prüft die Bridge, zweiter die Modellliste des Backends. `/health` überprüft nicht die Verfügbarkeit des Modellservers.

## Beispiel: Hermes und oMLX

1. oMLX starten und ein Modell laden; den tatsächlichen API-Port prüfen (Beispiel: 8000).
2. AgentBridge wie oben starten.
3. In der benutzerdefinierten OpenAI-kompatiblen Anbieterkonfiguration des Agenten `http://127.0.0.1:8010/v1` als Basis-URL hinterlegen.
4. Den exakten Modellnamen aus `/v1/models` verwenden.

Der Ablauf ist ein Integrationsvorschlag, kein bereits durchgeführter Hermes-/oMLX-Test. Ein Client-Schlüssel kann, falls die Client-Software ein Feld verlangt, ein Platzhalter sein; die lokale Bridge authentifiziert Clients derzeit nicht.

## Beispielanfrage

Den Modellnamen durch einen tatsächlich verfügbaren Namen ersetzen:

```bash
curl http://127.0.0.1:8010/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"MODELLNAME","stream":false,"messages":[{"role":"user","content":"Wie ist das Wetter in Nürnberg?"}],"tools":[{"type":"function","function":{"name":"wetter","description":"Fragt Wetterdaten ab","parameters":{"type":"object","properties":{"stadt":{"type":"string"}},"required":["stadt"],"additionalProperties":false}}}],"tool_choice":"required"}'
```

Die Antwort enthält bei Erfolg einen validierten Tool-Aufruf. Die Wetterfunktion ist nur beispielhaft definiert und wird nicht von AgentBridge ausgeführt. Der Header `X-KIsiert-Retries` zeigt die Anzahl der Wiederholungen für erfolgreiche Anfragen.

## Schnittstellen und Grenzen

| Funktion | Stand |
|---|---|
| `GET /health` | Implementiert |
| `GET /v1/models` | Weiterleitung |
| `POST /v1/chat/completions` | Einzelantworten als JSON oder gepufferte SSE-Ausgabe |
| JSON-Schema 2020-12 (eingeschränkte Referenzen) | Implementiert |
| Wiederholungen | 0–2, standardmäßig 1 |
| Streaming / SSE | Gepufferte SSE-Ausgabe nach Validierung, kein Token-Streaming |
| Textbasierte Tool-Aufrufe automatisch umwandeln | Nicht unterstützt |
| Vision / Bilder | Keine eigene Verarbeitung; nicht mit realen Modellen getestet |
| Berechtigungen / Tool-Ausführung | Nicht Teil dieser Version |
| Backend-Kompatibilität | oMLX, Ollama, LM Studio und llama.cpp sind geplante Integrationsziele; noch keine realen Modellserver-Tests |

## Sicherheit und Datenschutz

Die Bridge lauscht ausschließlich auf IPv4-Loopback. Das Backend muss ebenfalls eine explizite Loopback-Adresse verwenden; Proxys und HTTP-Weiterleitungen sind deaktiviert. Browser-Anfragen mit Origin-Header und fremde Host-Header werden abgewiesen. Es gibt keine Telemetrie und keine Inhaltsprotokollierung. Die Software lädt selbst keine Modelle herunter. Eine vollständig lokale Ausführung setzt auch einen lokal arbeitenden Backend-Server voraus.

Die Bridge ist **keine Sandbox und keine Autorisierungsschicht**. Schema-konforme Aufrufe können gefährlich oder sachlich falsch sein. Wiederholungen können die Modellabsicht verändern; sensible Aktionen müssen vom Agenten unabhängig geprüft und gegebenenfalls bestätigt werden. Lokale Prozesse können die API aufrufen. Nicht ins Internet oder in ein gemeinsam genutztes Netzwerk exponieren. Unvertrauenswürdige Anfragen und Schemata sind nicht der Einsatzzweck dieser Alpha-Version.

## Entwicklung

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

Die Tests verwenden simulierte Antworten und einen lokalen Testserver; sie messen keine Modellqualität. Der [Integrations- und Benchmark-Leitfaden](docs/integrations.md) beschreibt den Vergleich mit realen Modellen.

Beiträge sind willkommen: reproduzierbare Modellfehler, Tests, Backend-Integrationen und Dokumentation. Bitte keine privaten Prompts, Schlüssel oder Kundendaten in Issues veröffentlichen.

Siehe [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) und [ROADMAP.md](ROADMAP.md).

Lizenz: Apache-2.0. Ein unabhängiges Open-Source-Projekt; keine offizielle Verbindung zu den genannten Modellservern oder Agenten.
