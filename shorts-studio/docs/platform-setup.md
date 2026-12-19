# Konten und API-Zugänge einrichten

Solange `PUBLISH_DRY_RUN=1` in `.env` steht, braucht das Programm **keine** Konten. Diese Anleitung
ist für den echten Betrieb. Alle Zugangsdaten landen nur in `.env`, `client_secret.json` oder
`tokens/` – diese Dateien sind in `.gitignore` und dürfen nie geteilt oder committet werden.

Die Abläufe stammen aus der Recherche ([research.md](research.md)); die Entwickler-Portale ändern
ihre Menüs häufig. Wenn ein Knopf anders heißt: Begriff in der jeweiligen Doku suchen.

> **Erst testen, dann veröffentlichen.** Alle drei Plattformen erlauben ohne Prüfung (Audit /
> App Review) nur eingeschränkte Uploads. Plane für die Prüfungen **mehrere Wochen** ein.

---

## YouTube (Shorts)

1. [console.cloud.google.com](https://console.cloud.google.com/) → neues Projekt anlegen, z. B. „Shorts Studio“.
2. **APIs & Dienste → Bibliothek** → „YouTube Data API v3“ aktivieren.
3. **OAuth-Zustimmungsbildschirm**: Typ „Extern“, App-Name, deine E-Mail. Unter **Testnutzer** dein
   Google-Konto eintragen (das Konto, dem der YouTube-Kanal gehört).
4. **Anmeldedaten → Anmeldedaten erstellen → OAuth-Client-ID → Anwendungstyp „Desktop-App“.**
   JSON herunterladen und als `shorts-studio/client_secret.json` speichern.
5. `python -m studio auth youtube` → Browser öffnet sich → Kanal wählen → zustimmen.
   Das Token wird in `tokens/youtube.json` gespeichert und automatisch erneuert.

Benötigte Rechte (werden automatisch angefragt): `youtube.upload` (Hochladen) und
`youtube.force-ssl` (Kommentare lesen).

**Einschränkungen:**

- Videos aus nicht geprüften API-Projekten werden von YouTube **automatisch auf „privat“** gesetzt.
  Für öffentliche Uploads: Antrag „YouTube API Services – Audit and Quota Extension“ (Formular in der
  YouTube-API-Doku unter „Quota and Compliance Audits“). Bis dahin kannst du die privaten Videos in
  YouTube Studio von Hand auf „öffentlich“ stellen – dann funktioniert auch die Kommentar-Abstimmung.
- Kontingent: 10.000 Einheiten/Tag. Ein Upload kostet laut aktueller Doku ca. 100 Einheiten
  (⚠ ältere Seiten nennen 1600), Kommentare/Statistiken je 1 Einheit. Bei 1 Post pro Tag unkritisch.
- Testmodus-Tokens des OAuth-Bildschirms laufen nach 7 Tagen ab, solange die App im Status „Testen“
  ist. Dann einfach `auth youtube` wiederholen – oder die App auf „In Produktion“ stellen.
- „Für Kinder“ ist bewusst **aus**: Bei „Made for Kids“ schaltet YouTube die Kommentare ab, und die
  Abstimmung funktioniert nicht mehr.

---

## Instagram (Reels)

Voraussetzungen: Instagram-**Professional-Konto** (Business oder Creator) und ein Meta-Developer-Konto.

1. In der Instagram-App: Einstellungen → Kontotyp → zu Professional wechseln.
2. [developers.facebook.com/apps](https://developers.facebook.com/apps) → **App erstellen** →
   Anwendungsfall „Instagram-API“ / Typ „Business“.
3. Produkt **„Instagram API with Instagram Login“** hinzufügen (einfachster Weg, keine Facebook-Seite nötig).
   Rechte: `instagram_business_basic`, `instagram_business_content_publish`,
   `instagram_business_manage_comments`, `instagram_business_manage_insights`.
4. Unter „Generate access tokens“ dein Instagram-Konto hinzufügen und ein Token erzeugen.
5. In `.env` eintragen:
   ```
   IG_ACCESS_TOKEN=<Token>
   IG_USER_ID=<Instagram-Konto-ID, wird beim Token angezeigt>
   IG_GRAPH_HOST=graph.instagram.com
   ```
   Wer stattdessen „with Facebook Login“ nutzt (IG-Konto mit Facebook-Seite verknüpft,
   Rechte `instagram_content_publish`, `instagram_manage_comments`, `instagram_manage_insights`),
   lässt `IG_GRAPH_HOST=graph.facebook.com`.

**Einschränkungen:**

- Für das **eigene** Konto reicht der Entwicklungsmodus (Standard Access). App Review ist erst nötig,
  wenn fremde Konten die App nutzen sollen.
- Instagram-Login-Tokens gelten **60 Tage**. Verlängern (Token muss mind. 24 h alt sein):
  `https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=<Token>`
  aufrufen und das neue Token in `.env` eintragen. Tipp für Facebook-Login: ein
  **System-User-Token** im Meta Business Manager läuft nicht ab.
  (`# shortcut:` Das Programm verlängert das Token nicht selbst – siehe ROADMAP.)
- Maximal **5 Hashtags** pro Reel (seit Dezember 2025) – die Captions halten das automatisch ein.
- Veröffentlichungslimit: 50–100 API-Posts pro 24 h, für uns irrelevant.
- ⚠ Ob der Upload über `graph.instagram.com` exakt wie über `graph.facebook.com` läuft, war in der
  Doku nicht eindeutig. Falls der erste echte Upload mit Instagram-Login scheitert, Fehlertext im
  Dashboard (Plan → Posts) ansehen und ggf. den Facebook-Login-Weg nehmen.

---

## TikTok

1. [developers.tiktok.com](https://developers.tiktok.com/) → mit TikTok-Konto anmelden → **Manage apps → Connect an app**.
2. Plattform **Desktop** wählen, Produkte **Login Kit** und **Content Posting API** hinzufügen.
   Bei Content Posting „Direct Post“ aktivieren.
3. Rechte (Scopes): `user.info.basic`, `video.publish`, `video.upload`, `video.list`.
4. Redirect-URI für Desktop eintragen: **`http://127.0.0.1:8765/callback/`**
5. Client Key und Client Secret in `.env`:
   ```
   TIKTOK_CLIENT_KEY=<Client Key>
   TIKTOK_CLIENT_SECRET=<Client Secret>
   TIKTOK_MODE=direct
   ```
6. App zur Prüfung einreichen (Sandbox reicht zum Testen), dann `python -m studio auth tiktok`.
   Token liegt danach in `tokens/tiktok.json`; das Refresh-Token (180 Tage) rotiert und wird bei
   jeder Erneuerung sofort gespeichert.

**Einschränkungen:**

- **Ohne Audit nur privat:** Uploads sind nur für dich sichtbar (`SELF_ONLY`), dein Konto muss
  dafür auf privat stehen, max. 5 Nutzer pro 24 h. Öffentliche Posts erst nach dem Audit.
- Die TikTok-Richtlinien verlangen für geprüfte Apps, dass der Creator Sichtbarkeit und
  Interaktionen selbst wählt. Ein vollautomatischer Poster kann daran im Audit scheitern.
  Ausweg: **`TIKTOK_MODE=inbox`** – das Video landet als Entwurf in deiner TikTok-App (Benachrichtigung),
  du tippst nur noch auf „Posten“ und setzt dabei das KI-Label.
- **Kommentare kann man bei TikTok per API nicht lesen.** TikTok-Zuschauer stimmen deshalb nicht mit;
  die Abstimmung läuft über YouTube und Instagram. Views/Likes/Kommentar-Anzahl/Shares werden aber
  geholt (Display API, Scope `video.list`).
- Ca. 15 Posts pro Tag und Konto (über alle Apps).

---

## Danach

1. In `.env`: `PUBLISH_DRY_RUN=0`.
2. Dashboard → **Plan** → nur eine Plattform auswählen, „🚀 Jetzt posten“, auf der Plattform nachsehen.
3. Klappt das, alle Plattformen aktivieren und den Scheduler (`python -m studio run`) laufen lassen.

Schlägt ein Upload fehl, steht er im Dashboard als **failed** mit Fehlertext. Er wird absichtlich
**nicht** automatisch wiederholt (das Video könnte trotzdem angekommen sein). Erst auf der Plattform
nachsehen, dann „Erneut versuchen“ klicken.
