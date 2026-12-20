# 🎬 Shorts Studio

> Uses **YouTube API Services** – [YouTube Terms of Service](https://www.youtube.com/t/terms) ·
> [Privacy Policy](PRIVACY.md) · [Terms of Use](TERMS.md) · [Google Privacy Policy](https://policies.google.com/privacy)

Automatische, **interaktive Cartoon-Shorts** für YouTube Shorts, Instagram Reels und TikTok.

Eine verzweigte Geschichte wird komplett vorab animiert (Erzähler-Stimme, Musik, Untertitel,
Hook am Anfang, A/B-Frage am Ende). Teil 1 geht zur eingestellten Uhrzeit online, die Zuschauer
schreiben **A** oder **B** in die Kommentare, und zum nächsten Termin postet das Programm
automatisch die Fortsetzung, die gewonnen hat. Ein Dashboard im Browser zeigt Termine, Captions,
den Stand der Abstimmung und wie gut („viral“) jedes Video läuft.

```
Teil 1 ──► Kommentare: A 6 · B 15 ──► Teil 2B ──► Kommentare ──► Finale 3BA
```

Mitgeliefert: die Geschichte **„The Light of Gull Rock“** (3 Ebenen, 7 Episoden, 4 Enden).

**Sprache:** Die Videos sind komplett **englisch** (Sprecher, Texte im Bild, Captions) – für das größere
Publikum und weil alle Sprach-Engines auf Englisch am natürlichsten klingen. Bedienung und Doku bleiben deutsch.

## Schnellstart

### 1. Programme installieren

| | Windows | Linux (Debian/Ubuntu) |
|---|---|---|
| Python ≥ 3.10 | [python.org](https://www.python.org/downloads/) („Add python.exe to PATH“ anhaken) | `sudo apt install python3 python3-venv` |
| ffmpeg | `winget install Gyan.FFmpeg` | `sudo apt install ffmpeg` |
| espeak-ng (nur Notbehelf, optional) | MSI von [github.com/espeak-ng/espeak-ng/releases](https://github.com/espeak-ng/espeak-ng/releases), danach `C:\Program Files\eSpeak NG` zum PATH hinzufügen | `sudo apt install espeak-ng` |

Prüfen: `ffmpeg -version` muss in einem **neuen** Terminal funktionieren.

### 2. Projekt einrichten

```bash
cd shorts-studio
python -m venv .venv
# Windows:  .venv\Scripts\activate      Linux:  source .venv/bin/activate
pip install -r requirements.txt
python -m studio voices         # Sprecher-Stimmen laden (einmalig, ~170 MB)
copy .env.example .env        # Linux: cp .env.example .env
```

In `.env` bleibt zunächst `PUBLISH_DRY_RUN=1` – damit wird **nichts** wirklich gepostet.

### 3. Videos rendern

```bash
python -m studio render stories/gullrock.json              # alle 7 Episoden (~3 Min.)
python -m studio render stories/gullrock.json --episode e1 # nur eine
```

Ergebnis: `output/gullrock/e1.mp4` usw. (1080×1920, 30 fps, H.264/AAC, je ca. 45–52 s).

### 4. Dashboard öffnen

```bash
python -m studio dashboard
```

Im Browser (nur auf diesem PC erreichbar, `http://127.0.0.1:8501`):

- **📅 Plan** – Serie anlegen, Datum + Uhrzeit pro Teil, Plattformen, „🚀 Jetzt posten“
- **🎞️ Episoden & Captions** – Videos ansehen, neu rendern, Titel/Text pro Plattform bearbeiten
- **🗳️ Abstimmung** – A/B-Stand je Plattform, Stimmen abrufen, Entscheidung notfalls manuell festlegen
- **📈 Analyse** – Views, Likes, Kommentare, Shares, Views pro Stunde und ein Viral-Score
  (`viral` / `gut` / `normal` / `schwach`, gemessen am Median deiner eigenen Videos)

### 5. Scheduler laufen lassen

Damit zu den Terminen gepostet wird, muss der Scheduler laufen, solange der PC an ist:

```bash
python -m studio run          # prüft jede Minute, Fenster offen lassen
```

Alternativ unter Windows per **Aufgabenplanung**: alle 5 Minuten `python -m studio run --once`
im Ordner `shorts-studio` (Python aus `.venv\Scripts\python.exe` verwenden).

War der PC aus, holt der Scheduler verpasste Termine nach – gibt den Zuschauern aber trotzdem
mindestens die halbe geplante Zeit zum Abstimmen, bevor der nächste Teil kommt.

## Alles per Kommandozeile

```bash
python -m studio schedule stories/gullrock.json --start "2026-12-20 21:00" --every-hours 24
python -m studio run --once
python -m studio auth youtube        # einmalig, öffnet den Browser
python -m studio auth tiktok         # einmalig, öffnet den Browser
python -m studio story-new "Ein Pinguin, der Angst vor Wasser hat"   # optional, siehe unten
```

## Testlauf ohne Konten (Dry-Run)

Mit `PUBLISH_DRY_RUN=1` schreibt jeder „Upload“ eine Zeile in `output/dryrun.jsonl`.
Kommentare kommen aus `output/dryrun_comments.json`, z. B.:

```json
{"e1": ["B!!", "Team B", "Option A bitte", "🅱️ auf jeden Fall", "Runter in die Klippenhöhle"]}
```

Serie mit Start „jetzt“ anlegen, `run --once` → Teil 1 wird „gepostet“; Datei oben anlegen;
nach dem nächsten Termin erneut `run --once` → **e2b** wird gepostet (B hat gewonnen).

## Echte Konten verbinden

Schritt-für-Schritt-Anleitung: **[docs/platform-setup.md](docs/platform-setup.md)**.
Kurz: YouTube braucht `client_secret.json` (Google Cloud), Instagram ein Business-/Creator-Konto
mit Token in `.env`, TikTok eine Developer-App. Danach `PUBLISH_DRY_RUN=0`.

⚠️ Ohne Freigabe (Audit) der jeweiligen Plattform sind neue Uploads bei YouTube **privat** und bei
TikTok **nur für dich sichtbar**. Das liegt an den Plattform-Regeln, nicht am Programm.

## Stimmen: Piper

Gesprochen wird mit [Piper](https://github.com/OHF-Voice/piper1-gpl) (kommt mit `requirements.txt`).
Die Stimmen lädst du einmalig:

```
python -m studio voices
```

Das lädt die englischen Stimmen „john“ und „norman“ (männlich) sowie „ljspeech“ (weiblich) nach `voices/`
(ca. 240 MB, alle **Public Domain**, also auch für monetarisierte Videos frei). Jede Figur in der Story-JSON hat `piper_model`, `piper_pitch`
(Tonhöhe, z. B. 1.25 = Roboter/Kind) und `piper_length` (Sprechtempo, größer = langsamer).
Fehlen die Stimmen, fällt das Programm auf espeak-ng zurück – das klingt robotisch und ist nur ein Notbehelf.

### Kostenlos und sehr natürlich: Chatterbox (lokal, MIT-Lizenz)

Ist [Chatterbox](https://github.com/resemble-ai/chatterbox) installiert, spricht es automatisch statt Piper
(ElevenLabs hat Vorrang, falls ein Key gesetzt ist). Kostenlos, auch für monetarisierte Videos.

- **Stimmen:** Chatterbox klont jede Figur aus einer ~10-s-Sprachprobe. Ohne eigene Probe liest Piper
  (CC0-Stimmen, vorher `python -m studio voices`) einen Satz in der Figurenstimme vor → `voices/refs/`.
  Eigene Probe: WAV nach `voices/` legen und in der Story `"chatterbox_ref": "voices/juna.wav"` setzen
  (nur deine eigene Stimme oder mit Erlaubnis!). `"chatterbox_exaggeration"`: 0.25 ruhig … 1.0 sehr dramatisch (Standard 0.5).
- **Erster Start** lädt das Modell (~3 GB) von HuggingFace. Fertige Sätze landen in `output/tts-cache/`.
- **Tempo:** gemessen auf 4 CPU-Kernen ca. 7× so lange wie die Sprechdauer; mit Grafikkarte deutlich schneller.
- Chatterbox setzt ein unhörbares Wasserzeichen (Perth) – passt zur KI-Kennzeichnungspflicht.

**Installation mit AMD-Grafikkarte (z. B. RX 7800 XT) unter Windows:**

1. Aktuellen AMD-Software-Adrenalin-Treiber installieren.
2. Eigenes venv mit **Python 3.12** (dafür baut AMD die Windows-Pakete).
3. PyTorch für ROCm aus AMDs Paketquelle für RDNA3-Karten (RX 7000) – so auf einer RX 7800 XT erfolgreich gelaufen:
   ```
   pip install --pre --index-url https://rocm.nightlies.amd.com/v2/gfx110X-all/ torch torchaudio
   ```
   Das sind tagesaktuelle Builds. Macht eine Version Ärger: stabile Pakete nach
   [AMDs Anleitung](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/install/installrad/windows/install-pytorch.html)
   ([unterstützte Karten](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityrad/windows/windows_compatibility.html), RX 7800 XT = gfx1101).
4. Chatterbox **ohne** seine feste PyTorch-Version installieren (sonst wird AMDs PyTorch überschrieben):
   ```
   pip install --no-deps chatterbox-tts==0.1.7
   pip install librosa==0.11.0 s3tokenizer transformers==5.2.0 diffusers==0.29.0 resemble-perth conformer==0.3.2 safetensors==0.5.3 pyloudnorm omegaconf
   ```
5. Prüfen: `python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"`
   → `True AMD Radeon RX 7800 XT`. Bei `False` läuft Chatterbox auf der CPU (funktioniert, nur langsam).
   Rote `MIOpen(HIP): Error … gfx908_metadata`-Zeilen sind harmlos (fehlende Optimierungsdateien, AMD rechnet trotzdem).

**Linux mit AMD:** PyTorch-ROCm-Pakete über den Auswahl-Assistenten auf [pytorch.org](https://pytorch.org/get-started/locally/)
(ROCm wählen), danach Schritt 4. **Ohne GPU:** `pip install torch==2.6.0 torchaudio==2.6.0`, danach Schritt 4.

### Beste Qualität: ElevenLabs

Steht `ELEVENLABS_API_KEY` in `.env`, spricht automatisch ElevenLabs (sonst Piper).

- **Stimmen:** jede Figur hat in der Story-JSON eine `elevenlabs_voice` (Voice-ID). Voreingestellt sind
  ElevenLabs-Standardstimmen: Erzähler George, Juna Jessica, Bolt Charlie, Lumi Laura, Nebelmann Brian,
  Kasimir Roger. Andere Stimme: in ElevenLabs unter *Voices* die ID kopieren (weitere Stimmen aus der
  *Voice Library* zu „My Voices“ hinzufügen) und eintragen.
- **Untertitel:** ElevenLabs liefert die Zeit jedes Buchstabens mit – die Wort-Untertitel sind damit exakt.
- **Kosten:** ca. 1 Credit pro Zeichen. Eine Geschichte mit 7 Folgen hat rund 4.000–4.500 Zeichen.
  Jede Antwort wird in `output/tts-cache/` gespeichert: neu rendern kostet nichts, nur geänderter Text.
- **Lizenz:** Für monetarisierte Videos brauchst du einen bezahlten Plan (im Gratis-Plan keine kommerzielle Nutzung).

## 3D-Look (Blender, malerisch)

Eine Geschichte mit `"style": "3d"` (z. B. `stories/gullrock.json`) wird als stilisierte 3D-Animation im
Malstil gerendert: Blender baut Figuren und Kulissen selbst (keine fremden Modelle), Untertitel, Hook und
Ton kommen wie bisher vom Programm.

1. Blender 5.x installieren: `winget install BlenderFoundation.Blender` (oder von blender.org).
   Wird es nicht gefunden, den Pfad zu `blender.exe` als `BLENDER=` in `.env` eintragen.
2. Grafikkarte: in Blender einmal *Edit → Preferences → System → Cycles Render Devices → HIP* wählen
   (AMD) und die Karte anhaken, dann *Save Preferences*.
3. Testen: `python -m studio render stories/gullrock.json --episode e1 --style 3d --preview`
   (halbe Auflösung, schnell). Ohne `--preview` in voller Qualität.

- Blender rendert 12 Bilder pro Sekunde; bricht ein Render ab, macht der nächste Aufruf dort weiter
  (Zwischenbilder in `output/<folge>.plates/`, werden nach Erfolg gelöscht).
- `--style 2d` erzwingt den gezeichneten Stil, `STUDIO_STYLE=2d` in `.env` für alle Geschichten.

## Eigene Musik / eigene Geschichten

- **Musik:** eigene Tracks (mp3/wav/ogg/flac/m4a, nur mit passender Lizenz!) in `music/` legen – jede Episode
  bekommt fest einen davon, geloopt auf Videolänge. Ohne Dateien wird passend zur Stimmung der Szene Musik
  erzeugt (lizenzfrei, weil selbst generiert).
- **Geschichten:** JSON in `stories/` – Format und Regeln in [docs/architecture.md](docs/architecture.md).
  Optional per LLM: `ANTHROPIC_API_KEY` und `STORY_MODEL` in `.env` eintragen, dann `story-new`.
  Fehlt eins davon, gibt es einfach keine Generierung – die vorhandenen Geschichten funktionieren immer.

## KI-Kennzeichnung

Jede Caption endet mit „🤖 Animiert mit KI-Unterstützung.“, bei TikTok (Direct Post) wird zusätzlich das
KI-Label gesetzt; im Entwurfsmodus (`TIKTOK_MODE=inbox`) setzt du es beim Posten in der App. Hintergründe: [docs/research.md](docs/research.md).

## Tests

```bash
python -m pytest -q
```

## Dokumentation

| Datei | Inhalt |
|---|---|
| [ROADMAP.md](ROADMAP.md) | Was fertig ist, was als Nächstes kommt |
| [docs/architecture.md](docs/architecture.md) | Datenfluss, Story-Format, Schnittstellen, Schutz vor Doppel-Posts |
| [docs/research.md](docs/research.md) | Recherche: Plattform-APIs, Erzähler, Animation, Musik, Hooks, Postzeiten, Recht |
| [docs/platform-setup.md](docs/platform-setup.md) | Konten und API-Zugänge einrichten |
| [docs/team.md](docs/team.md) | Wer im Agenten-Team was gebaut hat |

## Sicherheit

Tokens liegen nur in `.env`, `client_secret.json` und `tokens/` – alles in `.gitignore`.
Das Dashboard ist nur lokal erreichbar (`.streamlit/config.toml`), weil es in deinem Namen posten kann.
