# Entwicklungsplan

## 0.1 – Kern
- [x] Lokale OpenAI-kompatible HTTP-Brücke
- [x] Tool-Namen, Aufruf-IDs und Argumente validieren
- [x] Begrenzte Wiederholungen und Fehlerantworten
- [x] Automatisierte Tests mit simulierten Antworten
- [x] Gepufferte SSE-Ausgabe nach vollständiger Validierung
- [x] Benchmark-Programm für direkte Anfragen und Anfragen über die Bridge

## Nächste Schritte (geplant)
- [ ] Reale Integrationstests mit Hermes und oMLX
- [ ] Reproduzierbare Testfälle für kleine Modelle, einschließlich ungültiger Tool-Namen
- [ ] Integrationen mit Ollama, LM Studio und llama.cpp prüfen
- [ ] Vergleichsmessungen mit und ohne Bridge: Erfolgsrate, Laufzeit, Wiederholungen, semantisch korrekte Aufrufe
- [ ] Token-Streaming für Text bei weiterhin validierten Tool-Aufrufen
- [ ] Optionaler, strikt begrenzter Adapter für textbasierte Tool-Aufrufe
- [ ] Authentifizierung, Ressourcenlimits und Sicherheitsprüfung vor breiterem Einsatz

Keine Termine oder Leistungssteigerungen werden zugesichert. Reale Messwerte werden erst nach reproduzierbaren Tests veröffentlicht.
