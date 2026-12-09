# Unkenntlich für KI-Plattformen

Kurz: Zwei Erweiterungen, die eine KI-Plattform aus offenen Bausteinen (Modell-Gateway LiteLLM, Oberfläche Open WebUI)
um zwei fehlende Funktionen ergänzen. Beide werden nur eingerichtet und konfiguriert, nicht programmiert.

| Erweiterung | Datei | Was sie kann | Einrichten |
|---|---|---|---|
| **Maskierung mit Ausnahmeliste** | [`litellm_ausnahmeliste.py`](litellm_ausnahmeliste.py) | Die Presidio-Schutzregel von LiteLLM maskiert personenbezogene Angaben vor jedem Modellaufruf. Begriffe auf einer Ausnahmeliste (Whitelist) bleiben stehen, etwa Namen und Funktionen der eigenen Verwaltung oder Ortsnamen. Die Liste pflegen Administratoren in einer Textdatei; Änderungen gelten ab der nächsten Anfrage | Datei neben die `config.yaml` legen, in `guardrails` als `guardrail: litellm_ausnahmeliste.PresidioMitAusnahmeliste` eintragen, `ausnahmeliste_datei` setzen; Beispiel: [`beispiel/litellm-config.yaml`](beispiel/litellm-config.yaml) |
| **Video als Kontext** | [`openwebui_video_kontext.py`](openwebui_video_kontext.py) | Open WebUI verschriftet den Ton eines Videos, zeigt dem Modell aber kein Bild daraus. Der Filter gibt einem bildfähigen Modell je Video gleichmäßig verteilte Einzelbilder mit Zeitangabe mit | in Open WebUI unter Verwaltung → Funktionen importieren, aktivieren, den bildfähigen Modellen zuordnen; Anzahl und Größe der Bilder sind Einstellungen |

**Grenzen (ehrlich):** Die Ausnahmeliste vergleicht genau (oder als regulärer Ausdruck, `ausnahme_vergleich: regex`);
sie nimmt Begriffe aus, keine ganzen Kategorien (das geht in LiteLLM schon über `pii_entities_config`). Video als
Kontext gibt Einzelbilder, keine durchgehende Bewegung; Bildinhalte gehen unverändert an das Modell und werden nicht
maskiert. Darum den Filter nur Modellen zuordnen, die Bilder dort verarbeiten dürfen.

**Geprüft:** Tests in [`../tests/test_plattform.py`](../tests/test_plattform.py) (ohne LiteLLM und Open WebUI) und der
Messlauf in [`messung/PLATTFORM.md`](../messung/PLATTFORM.md) mit LiteLLM v1.112.1, Presidio und Open WebUI v0.13.5.
