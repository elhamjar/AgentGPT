# Architektur & Schnittstellen-Verträge

Dieses Dokument wurde **vor** dem Code geschrieben, damit jede Rolle im Team
ihre Dateien unabhängig bauen konnte. Es ist die verbindliche Referenz: wer
eine Signatur ändert, ändert sie hier mit.

## Datenfluss

```
stories/*.json ──► story.py (laden, prüfen, Ebenen)
                      │
                      ▼
   render.py ◄── narrator.py (Sprache + Wort-Zeiten)
      │      ◄── music.py    (Hintergrundmusik, numpy)
      │      ◄── animate.py  (ein Bild pro Frame, Pillow)
      ▼
 output/<story-id>/<episode-id>.mp4   (1080x1920, 30 fps, H.264 + AAC)
      │
      ▼
 scheduler.py ──► captions.py (Titel/Text/Hashtags je Plattform)
      │       ──► publish/{youtube,instagram,tiktok}.py  (upload, comments, stats)
      │       ──► votes.py     (A/B aus Kommentaren zählen)
      │       ──► analytics.py (Viralitäts-Score)
      ▼
 studio.db (sqlite)  ◄──► app.py (Streamlit-Dashboard)
```

Ablauf einer Serie: Ebene 0 (Start-Episode) wird zur ersten Release-Zeit
gepostet. Zur nächsten Release-Zeit liest der Scheduler die Kommentare der
zuletzt geposteten Episode auf allen Plattformen, zählt A/B, merkt sich die
Entscheidung (`decisions`) und postet die Gewinner-Episode der nächsten Ebene.
Endet der Baum (Episode mit `"ending": true`), ist die Serie fertig.

## Dateien

```
shorts-studio/
  studio/__init__.py      ROOT, out_dir(), .env-Lader
  studio/story.py         load, validate, levels, generate (optional, LLM)
  studio/captions.py      build
  studio/narrator.py      engine, synth, load_wav
  studio/music.py         make, pick
  studio/animate.py       Zeichnen: Hintergründe, Figuren, Texte, frame()
  studio/render.py        render_episode
  studio/publish/__init__.py   PLATFORMS, get(), Dry-Run
  studio/publish/youtube.py    auth, upload, comments, stats
  studio/publish/instagram.py  upload, comments, stats
  studio/publish/tiktok.py     auth, upload, comments, stats
  studio/db.py            connect (Schema)
  studio/votes.py         parse, count, winner
  studio/analytics.py     score, table
  studio/scheduler.py     create_series, run_once, loop
  studio/__main__.py      CLI
  studio/app.py           Dashboard
  stories/gullrock.json
  tests/
  music/                  optional: eigene Musikdateien (wav/mp3/ogg)
  tokens/                 OAuth-Tokens (git-ignoriert)
  output/                 Renderings, Dry-Run-Logs (git-ignoriert)
  studio.db               Datenbank (git-ignoriert)
```

## Story-JSON

```json
{
  "id": "gullrock",
  "title": "The Light of Gull Rock",
  "language": "en",
  "default_option": "A",
  "hashtags": ["#Cartoon", "#YouDecide", "#Mystery", "#Storytime"],
  "characters": {
    "erzaehler": {"name": "Narrator", "narrator": true,
                  "voice": {"espeak": "en-us+m3", "pitch": 42, "speed": 158}},
    "juna": {"name": "June", "kind": "human", "color": "#f28c28",
             "skin": "#f1c27d", "hair": "#5b3a29",
             "voice": {"espeak": "en-us+f4", "pitch": 68, "speed": 165}}
  },
  "start": "e1",
  "episodes": {
    "e1": {
      "title": "The Light That Should Stay Dark",
      "hook": "This lighthouse has been dark for one hundred years. Tonight, it blinked.",
      "scenes": [
        {"bg": "strand_nacht", "speaker": "erzaehler", "cast": ["juna", "bolt"],
         "mood": "mysterious", "text": "Gull Rock. A tiny island, far out at sea. June and her robot Bolt are picking up driftwood when it happens."}
      ],
      "question": "Where should June go first?",
      "options": {
        "A": {"label": "The lighthouse tower", "next": "e2a"},
        "B": {"label": "Secret cave below", "next": "e2b"}
      }
    },
    "e3aa": {"title": "…", "hook": "…", "scenes": ["…"],
             "ending": true, "outro": "You decided! …"}
  }
}
```

Regeln (prüft `story.validate`):
- `start` und jedes `next` zeigen auf existierende Episoden; jede Episode ist vom Start erreichbar; keine Zyklen.
- Jede Episode hat `title`, `hook`, mindestens eine Szene. Jede Szene hat `bg`, `speaker` (Schlüssel in `characters`), `text`; `cast` (Liste von Figuren-Schlüsseln, optional) und `mood` (optional).
- Nicht-Enden haben `question` und `options` mit genau `A` und `B` (je `label`, `next`). Enden haben `"ending": true` und `outro`.
- Genau eine Figur hat `"narrator": true` (spricht Hook und Frage/Outro, wird nicht gezeichnet).
- `kind` der gezeichneten Figuren: `human` (Felder `color`, `skin`, `hair`, optional `beard`), `robot`, `star`, `ghost`.
- `mood`: `mysterious`, `tense`, `happy`, `sad`, `epic` (steuert Musik und Gesichtsausdruck).
- `bg`: `strand_nacht`, `meer_nacht`, `leuchtturm_innen`, `turmspitze`, `hoehle`, `tunnel`, `sternenhimmel`, `morgen`; unbekannte Namen werden als Farbverlauf gezeichnet.

„Ebene“ einer Episode = Abstand vom Start (Start = 0). Eine Serie hat pro Ebene einen Release-Termin.

## Funktions-Verträge

```python
# studio/__init__.py
ROOT: Path                         # shorts-studio/
def out_dir() -> Path              # $STUDIO_OUTPUT oder ROOT/"output"

# studio/story.py
def load(path) -> dict             # lädt + validiert, wirft ValueError
def validate(story: dict) -> None  # wirft ValueError mit allen Problemen
def levels(story) -> dict[str, int]
def narrator_id(story) -> str
def available() -> bool            # ANTHROPIC_API_KEY und STORY_MODEL gesetzt?
def generate(premise: str, out_path) -> Path   # LLM, nur wenn available()

# studio/captions.py
def build(story, episode_id, platform, next_release: str | None = None) -> dict
#   -> {"title": str, "text": str, "hashtags": list[str]}
#   youtube: title <= 100 Zeichen inkl. " #Shorts", text = Beschreibung (ohne < >)
#   instagram: text = Caption <= 2200 Zeichen, max. 5 Hashtags
#   tiktok: text = Caption <= 2200 Zeichen

# studio/narrator.py
SR = 44100
def engine() -> str                # "elevenlabs" (Key) | "chatterbox" (installiert) | "piper" | "espeak" | "silent"
def synth(text, voice: dict, wav_path, engine=None) -> list[tuple[str, float, float]]
#   schreibt wav, liefert (wort, start_s, ende_s)
def load_wav(path, speed=1.0) -> np.ndarray   # float32 mono, SR; speed > 1 = schneller + höher
# voice-Felder je Figur: elevenlabs_voice | chatterbox_ref, chatterbox_exaggeration | piper_model, piper_pitch, piper_length | espeak, pitch, speed

# studio/music.py
def make(seconds, mood, seed=0) -> np.ndarray        # float32 mono, SR
def pick(seconds, mood, seed=0, music_dir=None) -> np.ndarray   # eigene Datei aus music/ oder make()

# studio/render.py
def render_episode(story, episode_id, out_path=None, max_seconds=None, engine=None) -> Path
#   Standard-Pfad: out_dir()/<story-id>/<episode-id>.mp4; schreibt atomar (.part -> mp4)

# studio/publish/__init__.py
PLATFORMS = ("youtube", "instagram", "tiktok")
def get(platform)                  # Modul oder DryRun-Objekt mit den drei Funktionen:
#   upload(video_path: Path, caption: dict) -> str          (remote_id)
#   comments(remote_id: str) -> list[str]
#   stats(remote_id: str) -> dict(views, likes, comments, shares)
#   PUBLISH_DRY_RUN=1: upload schreibt eine Zeile in out_dir()/dryrun.jsonl und liefert
#   "dry-<platform>-<episode>"; comments liest out_dir()/dryrun_comments.json
#   ({"<remote_id oder episode_id>": ["A", "B!", ...]}).

# studio/votes.py
def parse(comment: str, options: dict) -> str | None   # "A" | "B" | None
def count(comments, options) -> dict                   # {"A": n, "B": m}
def winner(counts, default="A") -> str

# studio/analytics.py
def score(stats: dict, hours: float, median_vph: float) -> dict  # vph, engagement, score, label
def table(con, now=None) -> list[dict]

# studio/scheduler.py
def create_series(con, story_path, first_release: datetime, every_hours: float, platforms) -> int
def run_once(con, now=None, render=render_episode) -> list[str]   # Log-Zeilen
def loop(con, interval_s=60)
```

## Datenbank (`studio.db`, sqlite3)

| Tabelle | Inhalt |
|---|---|
| `series(id, story_path, platforms, created_at)` | eine Zeile pro Serie; `platforms` = "youtube,instagram,tiktok" |
| `releases(series_id, level, release_at)` | Release-Termin pro Ebene, lokale Zeit `YYYY-MM-DDTHH:MM` |
| `decisions(series_id, level, episode_id, how, decided_at)` | welche Episode auf Ebene X läuft und warum (`start`, `Stimmen A:3 B:7`, `manuell`) |
| `posts(id, series_id, episode_id, platform, status, remote_id, error, posted_at)` | `status`: `uploading` → `posted` oder `failed`; UNIQUE(series, episode, platform) |
| `captions(series_id, episode_id, platform, title, text)` | im Dashboard bearbeitete Captions (überschreiben die generierten) |
| `votes(series_id, episode_id, platform, a, b, fetched_at)` | letzter Stand der Abstimmung |
| `stats(post_id, fetched_at, views, likes, comments, shares)` | Zeitreihe der Kennzahlen |

## Schutz vor Doppel-Posts und Datenverlust

1. Vor dem Upload wird `posts` mit `status='uploading'` geschrieben und committet. Die UNIQUE-Bedingung verhindert eine zweite Zeile.
2. Nach Erfolg: `posted` + `remote_id`. Bei Exception: `failed` + Fehlertext.
3. `uploading` oder `failed` werden **nie automatisch wiederholt** – der Upload könnte serverseitig doch angekommen sein. Im Dashboard gibt es „Erneut versuchen“, nachdem man auf der Plattform nachgesehen hat.
4. Entscheidungen (`decisions`) werden einmal geschrieben und nie überschrieben; spätere Kommentare ändern eine bereits gepostete Ebene nicht.
5. Renderings werden erst als `.part` geschrieben und dann umbenannt, damit nie ein halbes Video hochgeladen wird.
6. TikTok-Refresh-Tokens rotieren: das neue Token wird sofort (atomar) gespeichert, bevor es benutzt wird.
7. Abstimmungszeit ist garantiert: War der PC aus und sind mehrere Termine überfällig, wartet die nächste Ebene,
   bis die vorige mindestens die Hälfte des geplanten Abstands wirklich online war (`scheduler.must_wait`).
   Ist die vorige Ebene nirgends erfolgreich gepostet, wird nicht weitergemacht.

## Bildaufbau (1080x1920, sichere Zonen)

- Oben 0–220 px: Plattform-UI (Tabs) → nur Hintergrund.
- 240–700 px: Hook-Banner (Satz für Satz, solange der Erzähler den Hook spricht, Mitte y = 500), Teil-Label.
- 700–1300 px: Figuren.
- 1300–1490 px: Namensschild des Sprechers und Wort-für-Wort-Untertitel (Mitte y = 1440, über den unteren 22 % mit Caption/Musik-UI).
- Rechts ab x ≈ 920 px: Like/Kommentar-Buttons → Text bleibt links davon (Mitte x ≈ 495).
- Endkarte: Frage + zwei große Antwort-Kästen A/B + „Kommentiere A oder B!“.
