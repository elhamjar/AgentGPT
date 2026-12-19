# Das Team („Office“)

Das Studio wurde wie ein kleines Büro organisiert: Eine CEO-Rolle schreibt zuerst die
Schnittstellen-Verträge ([architecture.md](architecture.md)), stellt Rollen ein, verteilt die Arbeit
und setzt am Ende alles zusammen. Jede Rolle arbeitet nur gegen diese Verträge und nur an ihren
eigenen Dateien. Für jede Rolle wurde eine Modellgröße festgelegt – je nachdem, wie viel
Urteilsvermögen die Aufgabe braucht.

| # | Rolle | Modellgröße | Aufgabe | Dateien |
|---|---|---|---|---|
| 1 | **CEO / Architektur** | groß | Verträge, Arbeitsteilung, Integration, Abnahme | `docs/architecture.md`, `studio/__init__.py` |
| 2 | **Recherche** | mittel | Plattform-APIs, Limits, Audits, TTS, Animation, Musik, Hooks, Postzeiten, Recht | `docs/research.md` |
| 3 | **Autor / Story** | groß | verzweigte Geschichte mit Hooks und Entscheidungen, Story-Format und Prüfung, optionaler Generator | `stories/moewenstein.json`, `studio/story.py` |
| 4 | **Animation & Ton** | groß | Figuren, Kulissen, Untertitel, Endkarten, Erzähler, Musik, Rendern | `studio/animate.py`, `studio/narrator.py`, `studio/music.py`, `studio/render.py` |
| 5 | **Publishing** | mittel | Uploader und Kommentare/Statistiken je Plattform, Login-Abläufe | `studio/publish/*` |
| 6 | **Backend** | mittel | Datenbank, Scheduler, Abstimmung, Captions, Viral-Score, Dashboard, CLI | `studio/db.py`, `studio/scheduler.py`, `studio/votes.py`, `studio/captions.py`, `studio/analytics.py`, `studio/app.py`, `studio/__main__.py` |
| 7 | **QA** | klein | Tests, Render-Prüfung (ffprobe, Einzelbilder), End-to-End-Probelauf, Lint | `tests/*` |
| 8 | **Doku** | klein | Anleitung, Roadmap, Einrichtung der Konten | `README.md`, `ROADMAP.md`, `docs/platform-setup.md` |

Modellgrößen: **groß** = stärkstes verfügbares Modell (kreative und schwierige Arbeit),
**mittel** = ausgewogenes Modell (gut beschriebene Technik), **klein** = schnelles, günstiges Modell
(Prüfen, Abarbeiten von Listen).

## Wie es diesmal tatsächlich lief

In der Umgebung, in der dieser Stand gebaut wurde, gab es **kein Werkzeug zum Starten von
Unteragenten**. Die CEO-Rolle hat deshalb alle Rollen **nacheinander selbst** übernommen – in genau
der Reihenfolge der Tabelle und jeweils nur gegen die Verträge in `architecture.md`, so als wäre es
eine andere Person. Die Modellgrößen oben sind die geplante Besetzung für spätere Läufe mit echtem Team.

Ablauf und Abnahme durch die CEO-Rolle:

1. Verträge geschrieben, bevor eine Zeile Code entstand.
2. Recherche → Entscheidungen in `research.md` (mit ⚠ bei unsicheren Punkten).
3. Story, Animation, Publishing, Backend gebaut; jede Rolle mit eigenen Tests.
4. Integration: `pytest` (26 Tests grün), alle 7 Episoden gerendert und per ffprobe geprüft,
   Einzelbilder angesehen und Fehler zurück an die Animation gegeben (Hook-Banner zu groß,
   Augenbrauen falsch herum, Untertitel über den Füßen, Nebelfahne über einer Hand – alles behoben),
   End-to-End-Probelauf im Testmodus (Kommentare „B“ → Teil 2B gepostet), Dashboard gestartet.
5. Beim Probelauf fiel eine Lücke auf (überfällige Termine → nächster Teil ohne Abstimmungszeit);
   Backend hat `must_wait` ergänzt, QA einen Test dazu.

## Für das nächste Mal: Auftrag pro Rolle

Jede Rolle bekommt: die Verträge (`architecture.md`), ihre Dateiliste, die Regel „kleinste
vollständige Lösung, Standardbibliothek zuerst, jede nicht triviale Logik mit kleinem Test“ und das
Abnahmekriterium (Tests grün; bei Animation: Bilder angesehen; bei Publishing: gemockter Ablauf).
Keine Rolle committet oder pusht – das macht nur, wer das Repository verwaltet.
