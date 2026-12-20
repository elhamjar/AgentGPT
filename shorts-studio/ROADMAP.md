# Roadmap

Stand: 19.12.2026 · ✅ = erledigt · ⬜ = offen · 🔑 = braucht deine Konten/Freigaben

## Phase 0 – Recherche & Architektur ✅

- [x] Plattform-APIs recherchiert: Upload, Kommentare, Statistiken, Limits, Audits ([docs/research.md](docs/research.md))
- [x] Erzähler-Optionen verglichen → Piper (thorsten), Fallback espeak-ng
- [x] Animations-Ansätze verglichen → jetzt prozedurales 2D, später Blender mit CC0-Assets
- [x] Hooks, Postzeiten (18–21 Uhr MEZ), KI-Kennzeichnung (EU AI Act Art. 50 ab 2.8.2026)
- [x] Schnittstellen-Verträge vor dem Code ([docs/architecture.md](docs/architecture.md))

## Phase 1 – Lauffähiges Studio (MVP) ✅

- [x] Story-Format (JSON-Baum mit A/B-Optionen) inkl. Prüfung auf Zyklen, tote Enden, fehlende Figuren
- [x] Beispielgeschichte „The Light of Gull Rock“ (zuerst deutsch als „Das Licht von Möwenstein“): 3 Ebenen, 7 Episoden, 4 Enden
- [x] Erzähler + Figurenstimmen (Piper → espeak-ng), Wort-Zeiten für Untertitel
- [x] Musik passend zur Stimmung (selbst erzeugt, lizenzfrei) oder eigene Tracks aus `music/`, Ducking unter der Stimme
- [x] Cartoon-Animation: 8 Hintergründe, 4 Figurentypen (Mensch, Roboter, Stern, Geist) mit Mimik, Blinzeln, Mundbewegung
- [x] Hook-Banner, Wort-für-Wort-Untertitel, Namensschilder, Endkarte „A oder B?“, Finale-Karte
- [x] Rendern zu 1080×1920 / 30 fps / H.264 + AAC, atomar (kein halbes Video)
- [x] Captions je Plattform (Titel-Länge, 5-Hashtag-Limit Instagram, KI-Hinweis, Termin des nächsten Teils)
- [x] Uploader YouTube, Instagram (Resumable Upload), TikTok (Direct Post oder Entwurf)
- [x] Abstimmung aus Kommentaren (A/B, 🅰️/🅱️, „Team B“, Options-Text), Gleichstand → Standard-Option
- [x] Scheduler mit Schutz vor Doppel-Posts, garantierter Abstimmungszeit bei verpassten Terminen
- [x] Viral-Score (Views/Stunde relativ zum eigenen Median × Engagement)
- [x] Dashboard: Termine, Captions bearbeiten, Abstimmung, manuelle Entscheidung, Analyse
- [x] Testmodus ohne Konten (`PUBLISH_DRY_RUN=1`), 29 automatische Tests
- [x] Geprüft: alle 7 Episoden gerendert (44–52 s), ffprobe ok, End-to-End-Probelauf (Kommentare „B“ → Teil 2B gepostet)

## Phase 2 – Livegang 🔑

- [ ] 🔑 Google-Cloud-Projekt + OAuth-Client, `python -m studio auth youtube`
- [ ] 🔑 Instagram-Professional-Konto + Meta-App + Token in `.env`
- [ ] 🔑 TikTok-Developer-App (Login Kit + Content Posting), `python -m studio auth tiktok`
- [ ] 🔑 YouTube-API-Audit beantragen (sonst sind Uploads privat)
- [ ] 🔑 TikTok-Audit beantragen (sonst nur `SELF_ONLY`) – oder dauerhaft `TIKTOK_MODE=inbox`
- [x] Piper als Standard-Sprecher: `python -m studio voices` lädt john, norman (m) + ljspeech (w), Public Domain; Figuren per Tonhöhe unterscheidbar
- [x] Videos komplett auf Englisch umgestellt (deutsche Stimmen klangen mit Akzent): Story, Texte im Bild, Captions, Abstimmung („A great story“ zählt nicht als A)
- [x] ElevenLabs als Sprecher (eine Stimme pro Figur, exakte Wort-Zeiten, Cache gegen doppelte Kosten)
- [x] Chatterbox (MIT, lokal, kostenlos) als Sprecher; Figurenstimmen aus Piper-Proben geklont oder eigene Aufnahme
- [x] Chatterbox auf der RX 7800 XT (ROCm-Nightly unter Windows): Folge 1 gerendert
- [ ] Erster echter Post je Plattform einzeln, Fehlertexte prüfen (⚠-Punkte in research.md: `is_aigc`-Feld, Instagram-Host, Quota)
- [ ] Unter Windows testen (Pfade, Schriften, espeak-ng im PATH, Aufgabenplanung)

## Phase 3 – Schönere Animation

- [x] Blender-Pipeline (headless `blender -b`): stilisierte 3D-Figuren und 8 Kulissen, selbst gebaut, malerischer Look (Kuwahara), Mund nach Stimme – `"style": "3d"`
- [ ] blendswap: nur Modelle mit **CC-0** oder **CC-BY** (dann Namensnennung) – jede Quelle in `CREDITS.md` mit Link und Lizenz
- [ ] Lippensynchron per Rhubarb Lip Sync statt Lautstärke-Mund
- [ ] Wort-Zeiten per Whisper-Alignment statt Schätzung, wenn mit Piper gerendert wird (mit ElevenLabs bereits exakt)
- [ ] Soundeffekte (Wellen, Donner, Schritte), Szenenübergänge
- [ ] Mehr Figurentypen und Kulissen für neue Geschichten

## Phase 4 – Wachstum & Komfort

- [ ] Geschichten-Generator weiter ausbauen (Premisse im Dashboard eingeben, Vorschau, Freigabe)
- [ ] Beste Postzeit aus den eigenen Analysedaten vorschlagen
- [ ] Gepinnter Kommentar mit der Frage / Antwort auf Kommentare
- [ ] Instagram-Token automatisch verlängern (60 Tage)
- [ ] Shares bei YouTube über die YouTube Analytics API
- [ ] Eine Stimme pro Person statt pro Kommentar zählen
- [ ] Zeitzonen sauber behandeln (jetzt: lokale PC-Zeit)
- [ ] Betrieb auf einem kleinen Server/VPS, damit der PC nicht laufen muss
- [ ] Mehrere Serien parallel mit gemeinsamer Analyse
