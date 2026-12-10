# Messlauf Plattform-Erweiterungen (Version 0.3.0, 09.12.2026)

Kurz: Beide Erweiterungen aus [`plattform/`](../plattform/README.md) laufen in den Fassungen, für die sie gebaut sind.
Gemessen am 09.12.2026 auf einem Linux-Rechner mit Docker (CPU, Grafikkarte belegt). Alle Daten sind erfunden
(**simuliert**): englischer Testsatz mit erfundenen Namen und Nummer, ein mit ffmpeg erzeugtes Video aus drei Tafeln.

## 1. Maskierung mit Ausnahmeliste (LiteLLM v1.112.1, Presidio 2.2.362)

Aufbau: [`plattform/compose.yaml`](plattform/compose.yaml). Das Gateway LiteLLM `ghcr.io/berriai/litellm:v1.112.1`
lädt [`litellm_ausnahmeliste.py`](../plattform/litellm_ausnahmeliste.py) als Schutzregel (Konfiguration
[`plattform/config.yaml`](plattform/config.yaml)); Presidio Analyzer und Anonymizer 2.2.362 (die Fassung `latest`
startete am 09.12.2026 keinen Arbeitsprozess, darum fest 2.2.362); als „Modell“ ein Echo-Endpunkt
([`plattform/echo.py`](plattform/echo.py)), der zurückgibt, was beim Modell ankommt. Sprache des Tests: Englisch (das
Standardabbild von Presidio bringt nur das englische Modell mit; die Ausnahmeliste wirkt sprachunabhängig).

Anfrage: „Please forward this to John Smith and Mary Jones, phone 212-555-0199.“ Ergebnisdatei:
[`plattform/ausnahmeliste-antworten.json`](plattform/ausnahmeliste-antworten.json).

| Ausnahmeliste | Beim Modell angekommen |
|---|---|
| „John Smith“ | Please forward this to John Smith and `<PERSON>`, phone `<UK_NHS>`. |
| leer (Datei geleert, kein Neustart) | Please forward this to `<PERSON>` and `<PERSON>`, phone `<UK_NHS>`. |
| wieder „John Smith“ (kein Neustart) | Please forward this to John Smith and `<PERSON>`, phone `<UK_NHS>`. |

Ergebnis: Begriffe auf der Liste bleiben stehen, alles andere wird wie bisher maskiert; Änderungen an der Datei gelten
ab der nächsten Anfrage. Nebenbefund: Presidio ordnet die Telefonnummer auf Englisch als `UK_NHS` ein; maskiert wird sie
trotzdem.

### 1.1 Bildaufträge (Version 0.3.1, 10.12.2026)

Derselbe Aufbau mit einem Bildmodell-Endpunkt am Echo. LiteLLM v1.112.1 allein gibt den Text eines Bildauftrags
(`/v1/images/generations`) **unmaskiert** weiter: Der Endpunkt legt den Auftrag als Chat-Nachricht ab, die Schutzregel
maskiert nur das Feld `prompt`, danach schreibt LiteLLM den Auftrag aus der unmaskierten Nachricht zurück
(`litellm/proxy/image_endpoints/endpoints.py`, Zeilen 164–178). Bildbearbeitungen (`/v1/images/edits`) maskiert LiteLLM
selbst. Ab 0.3.1 gleicht die Erweiterung die Nachricht an; Ergebnis mit Ausnahmeliste „John Smith“:

| Weg | Beim Bildmodell angekommen |
|---|---|
| Bilderzeugung, LiteLLM allein | Poster for Mary Jones, phone 212-555-0199 |
| Bilderzeugung, mit 0.3.1 | Poster for `<PERSON>` and John Smith, phone `<UK_NHS>` |
| Bildbearbeitung, mit 0.3.1 | Add a sign saying `<PERSON>` and John Smith, phone `<UK_NHS>` |
| Chat, mit 0.3.1 | Please forward this to John Smith and `<PERSON>`, phone `<UK_NHS>`. |

## 2. Video als Kontext (Open WebUI v0.13.5)

Aufbau: `ghcr.io/open-webui/open-webui:v0.13.5`, der Filter
[`openwebui_video_kontext.py`](../plattform/openwebui_video_kontext.py) als Funktion importiert, aktiviert und global
zugeordnet; Modell Gemma 4 12B (Ollama, auf der CPU). Skript: [`plattform/video_test.py`](plattform/video_test.py)
(legt ein Testkonto nur für diese Instanz an). Open WebUI gestartet mit
`docker run -d --name owui-test --network host -e PORT=3300 -e HOST=127.0.0.1 -e OLLAMA_BASE_URL=http://127.0.0.1:11434 -v owui-test-daten:/app/backend/data ghcr.io/open-webui/open-webui:v0.13.5`
(Ollama-Adresse an den eigenen Rechner anpassen). Video: [`plattform/testvideo.mp4`](plattform/testvideo.mp4), 30 s, drei
Tafeln je 10 s („Haushalt 2027“, „Bauantrag Nr. 4711“, „Sitzung am 14. Januar“), ohne Ton. Frage: „Welche Texte stehen
nacheinander im Video? Antworte kurz mit Zeitangabe.“ Filter: 6 Einzelbilder (bei 0:02, 0:08, 0:12, 0:18, 0:22, 0:28).

Antwort (842,6 s auf der CPU, [`plattform/video-antwort-gemma4_12b.json`](plattform/video-antwort-gemma4_12b.json)):
„0:02: Haushalt 2027 · 0:08: Bauantrag Nr. 4711 · 0:12: Sitzung am 14. Januar“ (gekürzt).

Ergebnis: Das Modell sieht das Video als Folge von Bildern und nennt alle drei Texte richtig und in der richtigen
Reihenfolge. **Grenzen:** Zwei Zeitangaben stimmen nicht (die Tafeln wechseln bei 0:10 und 0:20); das Modell las die
Zeiten ungenau, obwohl jedes Bild seine Zeit trägt. Bewegung zwischen den Bildern sieht es nicht. Die Dauer gilt für
die CPU; mit Grafikkarte ist sie ein Bruchteil (nicht gemessen).

## 3. Tests

[`../tests/test_plattform.py`](../tests/test_plattform.py): 7 Tests (Liste lesen, Anfrage ergänzen, Neulesen bei
Änderung, Videoerkennung, Zeitpunkte, Nachricht ergänzen), am 09.12.2026: 7 bestanden.
