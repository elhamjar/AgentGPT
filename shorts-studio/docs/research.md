# Recherche (Stand: 19.12.2026)

Quellen wurden per Websuche am 19.12.2026 geprüft. Die Original-Dokumentationsseiten
(developers.google.com, developers.facebook.com, developers.tiktok.com) waren aus der
Entwicklungsumgebung nicht direkt abrufbar; die Angaben stammen aus den Suchergebnissen
dieser Seiten. Punkte mit **⚠ unsicher** vor dem Livegang in der jeweiligen Doku nachprüfen.

## 1. Plattform-APIs

### YouTube Data API v3 (Shorts)

- Es gibt **keine eigene Shorts-API**. Ein Video ist ein Short, wenn es hochkant oder quadratisch und höchstens **3 Minuten** lang ist (gilt für Uploads ab 8.12.2025). `#Shorts` im Titel schadet nicht, entscheidet aber nicht. [YouTube-Hilfe: Drei-Minuten-Shorts](https://support.google.com/youtube/answer/15424877?hl=en)
- Upload per `videos.insert` (resumable). **Kontingent:** Laut Revision History vom 10.07.2025 kostet ein Upload jetzt „ca. 100 Einheiten“ statt ca. 1600; Standard-Kontingent 10.000 Einheiten/Tag, Uploads haben zusätzlich einen eigenen Topf (ca. 100 Aufrufe/Tag). ⚠ unsicher: Die Quota-Rechner-Seiten widersprechen sich teilweise (1600 vs. 100) – im Google Cloud Console → Kontingente nachsehen. [Revision History](https://developers.google.com/youtube/v3/revision_history), [Quota-Rechner](https://developers.google.com/youtube/v3/determine_quota_cost)
- **Private-Sperre:** Videos aus nicht geprüften API-Projekten (angelegt nach dem 28.07.2020) werden automatisch **privat** gesetzt. Öffentlich erst nach dem „YouTube API Services Audit“. [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert), [Quota & Compliance Audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)
- Kommentare: `commentThreads.list` (1 Einheit), Statistik: `videos.list?part=statistics` (1 Einheit). Shares liefert die Data API nicht (nur YouTube Analytics API) → wir setzen 0.
- KI-Kennzeichnung: Feld `status.containsSyntheticMedia` (seit 30.10.2024) für **realistisch** veränderte/synthetische Inhalte. [Videos-Ressource](https://developers.google.com/youtube/v3/docs/videos)
- **Wichtig für die Abstimmung:** Wird ein Video als „Made for Kids“ markiert, sind Kommentare deaktiviert. Unsere Geschichte ist familienfreundlich, richtet sich aber an ein allgemeines Publikum → `selfDeclaredMadeForKids=false`. Wer gezielt Kinder anspricht, muss „Made for Kids“ setzen und verliert dann die Kommentar-Abstimmung auf YouTube.

### Instagram Content Publishing (Reels)

- Voraussetzung: **Professional-Konto (Business oder Creator)**. Zwei Wege: „Instagram API with Instagram Login“ (graph.instagram.com, Rechte `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments`) oder „with Facebook Login“ (graph.facebook.com, IG-Konto mit Facebook-Seite verknüpft). [Content Publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/), [Business Login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login)
- **Resumable Upload ohne eigenes Hosting:** 1) `POST /<IG_USER_ID>/media` mit `media_type=REELS&upload_type=resumable` → Container-ID + `uri`; 2) Bytes an `https://rupload.facebook.com/ig-api-upload/<version>/<container>` mit Headern `Authorization: OAuth <token>`, `offset: 0`, `file_size: <bytes>`; 3) Status `status_code` abfragen bis `FINISHED`; 4) `POST /<IG_USER_ID>/media_publish?creation_id=…`. [Resumable Uploads](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads)
  ⚠ unsicher: Die Doku zeigt den Ablauf mit graph.facebook.com; ob er identisch über graph.instagram.com läuft, ist nicht eindeutig. Deshalb ist der Host per `IG_GRAPH_HOST` umstellbar.
- **Limit:** Meta nennt je nach Seite 100 bzw. 50 per API veröffentlichte Beiträge pro 24 h (früher 25). Aktuellen Stand liefert `GET /<IG_ID>/content_publishing_limit`. Für uns (1 Post/Tag) irrelevant. [Publishing Limit](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit)
- **Hashtags:** Seit Dezember 2025 erlaubt Instagram nur noch **5 Hashtags** pro Beitrag/Reel (vorher 30). [Social Media Today](https://www.socialmediatoday.com/news/instagram-implements-new-limits-on-hashtag-use/808309/), [Business Today, 19.12.2025](https://www.businesstoday.in/technology/news/story/no-more-hashtag-stuffing-instagram-limits-hashtag-usage-to-just-5-per-reel-and-post-507444-2025-12-19)
- Insights: Metrik `plays` ist seit 21.04.2025 abgeschafft, Ersatz ist `views`; `shares`, `reach`, `saved` weiter verfügbar. ⚠ unsicher: Ein Drittanbieter meldet weitere Abkündigungen 2026 – vor dem Livegang prüfen. [Media Insights](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights/), [Meta-Blog 21.01.2025](https://developers.facebook.com/blog/post/2025/01/21/making-it-easier-to-build-integrations-across-the-instagram-api-and-marketing-api/)
- Kommentare: `GET /<media-id>/comments?fields=text` (Recht `instagram_business_manage_comments` bzw. `instagram_manage_comments`). Für Fremdkonten nötig: App Review mit Advanced Access; für das eigene Konto reicht Standard Access im Entwicklungsmodus.
- Token: Instagram-Login-Tokens gelten 60 Tage und lassen sich mit `GET graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token` verlängern (Token mind. 24 h alt). [Refresh Access Token](https://developers.facebook.com/documentation/instagram-platform/reference/refresh_access_token)

### TikTok Content Posting API

- Ablauf Direct Post: `POST /v2/post/publish/creator_info/query/` (Privatsphäre-Optionen, `max_video_post_duration_sec`; 20 Anfragen/min) → `POST /v2/post/publish/video/init/` mit `post_info` + `source_info: {source: FILE_UPLOAD, video_size, chunk_size, total_chunk_count}` → Chunks per `PUT upload_url` mit `Content-Range: bytes a-b/total` → `POST /v2/post/publish/status/fetch/` (30 Anfragen/min) bis `PUBLISH_COMPLETE`/`FAILED`. [Direct Post](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post), [Media Transfer Guide](https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide), [Post-Status](https://developers.tiktok.com/doc/content-posting-api-reference-get-video-status)
- Chunks: `total_chunk_count = floor(video_size / chunk_size)`; Dateien < 5 MB in einem Stück, > 64 MB in mehreren Chunks (5–64 MB, max. 1000). ⚠ teils nur Drittquellen. [adaptlypost](https://adaptlypost.com/blog/tiktok-api-chunk-size-64mb-limit)
- **Unauditiert = privat:** Nicht geprüfte Clients posten nur mit Sichtbarkeit `SELF_ONLY`, das Konto muss beim Posten privat sein, max. 5 Nutzer pro 24 h. Öffentlich erst nach dem Audit (Dauer laut Drittquellen Tage bis 2 Wochen). [Content Sharing Guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines)
- Tageslimit Direct Post: typischerweise ca. **15 Posts pro Creator-Konto/Tag**, geteilt über alle Apps.
- **KI-Label:** Feld `is_aigc` (bool) markiert Inhalte als „Creator labeled as AI-generated“. ⚠ unsicher, ob es bei Video in `post_info` steht (so laut Drittquelle) – wir senden es dort. [adaptlypost](https://adaptlypost.com/blog/tiktok-ai-generated-label), [Upload-Post](https://docs.upload-post.com/guides/ai-content-labeling)
- Die Guidelines verlangen für auditierte Apps eine UI, in der der Creator Privatsphäre, Kommentar-/Duett-Einstellungen und Musik-Bestätigung selbst wählt. Ein vollautomatischer Poster kann daran im Audit scheitern. Ausweg: `TIKTOK_MODE=inbox` (Video landet als Entwurf in der TikTok-App, Veröffentlichen per Fingertipp).
- **Kommentare lesen geht nicht:** Display API (`/v2/video/query/`: `view_count`, `like_count`, `comment_count`, `share_count`) liefert nur Zahlen. Kommentartexte gibt es nur in der Research API (nur für zugelassene Forschende). → TikTok liefert bei uns **nur Statistiken**, die Abstimmung läuft über YouTube + Instagram. [Display API](https://developers.tiktok.com/doc/tiktok-api-v2-video-query/), [Research API Kommentare](https://developers.tiktok.com/doc/research-api-specs-query-video-comments)
- Login: Desktop-Apps nutzen `https://www.tiktok.com/v2/auth/authorize/` mit Redirect auf `http://127.0.0.1:<port>` und **PKCE mit hex-kodiertem SHA256** (nicht base64url!). Access-Token kurzlebig, Refresh-Token 180 Tage und **rotiert** bei jedem Refresh. [Login Kit Desktop](https://developers.tiktok.com/doc/login-kit-desktop), [Token-Verwaltung](https://developers.tiktok.com/doc/oauth-user-access-token-management), [n8n PR zum Hex-Format](https://github.com/n8n-io/n8n/pull/15160)

## 2. Erzähler (Text-to-Speech)

| Option | Lizenz/Kosten | Deutsch | Bewertung |
|---|---|---|---|
| **Piper** + Stimme `de_DE-thorsten` | Engine Open Source, Thorsten-Datensatz CC0 (Repo-Tag teils MIT) | gut, natürlich | **Empfehlung**: offline, kostenlos, schnell auf CPU. [Model Card](https://huggingface.co/rhasspy/piper-voices/blob/main/de/de_DE/thorsten/medium/MODEL_CARD) |
| Kokoro-82M | Apache-2.0 | nur Community-Finetunes (Thorsten, „Martin“), eigene Fork-Pakete nötig | sehr gute Qualität, Einrichtung aufwendiger. [Thorsten-Voice/Kokoro](https://huggingface.co/Thorsten-Voice/Kokoro) |
| espeak-ng | GPL, kostenlos | verständlich, deutlich robotisch | **Fallback**, überall installierbar, viele Stimmvarianten (f1–f5, m1–m8) |
| ElevenLabs | Starter ca. 5–6 $/Monat (kommerzielle Lizenz ab Starter, Free ohne) | sehr gut | beste Qualität, laufende Kosten, Cloud. ⚠ Preise variieren je Quelle. [Pricing](https://elevenlabs.io/pricing/api) |
| OpenAI TTS | nutzungsbasiert | gut | nicht weiter geprüft; Cloud-Abhängigkeit |
| **Chatterbox Multilingual** (Resemble AI) | MIT, kostenlos, lokal | ja (`de`) | sehr natürlich, Stimme aus ~10 s Probe klonbar, Emotionsregler; braucht PyTorch, schnell nur mit GPU. Hersteller nennt 63 % Präferenz ggü. ElevenLabs (eigene Angabe). [Modellseite](https://www.resemble.ai/learn/models/chatterbox-multilingual) |
| Coqui XTTS-v2, F5-TTS, Fish Speech | Modelle **nicht kommerziell** | ja | für monetarisierte Videos ungeeignet |

**Entscheidung:** `narrator.py` nutzt Piper, wenn `PIPER_MODEL` gesetzt ist, sonst espeak-ng, sonst
eine stumme Spur (nur Tests). Jede Figur bekommt eigene espeak-Stimme/Tonhöhe; bei Piper optional
ein eigenes Modell pro Figur (`voice.piper_model`). Wort-Zeiten werden proportional zur Wortlänge
im hörbaren Bereich verteilt (Upgrade: Whisper-Alignment).

## 3. Animation

| Ansatz | Kosten | Konsistenz der Figuren | Aufwand |
|---|---|---|---|
| **Prozedurales 2D (Pillow + ffmpeg)** | 0 € | perfekt (gleicher Code = gleiche Figur) | gering, läuft auf jedem PC |
| Blender + freie Assets (CC0) | 0 €, viel Rechenzeit | sehr gut | hoch (Rigging, Lippen, Render-Farm) |
| KI-Videogeneratoren (Veo, Kling, Runway) | ca. 0,03–0,40 $ pro Sekunde (45-s-Folge ≈ 1,5–18 $) | schwankend, Figuren „driften“ zwischen Clips | mittel, plus Kennzeichnungspflicht. [invideo-Preisvergleich Aug 2026](https://invideo.io/blog/ai-video-model-pricing), [json2video](https://json2video.com/video-models/) |

**Entscheidung Phase 1–2:** prozedurales 2D. Figuren werden aus Formen gezeichnet (Kopf, Körper,
blinzelnde Augen, Mund folgt der Lautstärke der Stimme, Wipp-Animation), Hintergründe werden pro
Szene einmal vorgezeichnet und langsam geschwenkt. Hook groß in den ersten Sekunden mit
„Zoom-Punch“, Wort-für-Wort-Untertitel, Endkarte mit A/B-Frage.

**Upgrade Phase 3:** Blender-Pipeline (headless `blender -b`), Figuren und Kulissen aus CC0-Paketen,
Lippensynchronität über Rhubarb Lip Sync. Jede fremde Datei wird in `CREDITS.md` mit Quelle und
Lizenz eingetragen.

### Freie Assets

- **Blend Swap:** Lizenzen pro Asset verschieden (CC-0, CC-BY, CC-BY-SA, CC-BY-NC, GAL). **Nur CC-0 und CC-BY** verwenden (CC-BY mit Namensnennung in `CREDITS.md`); NC ist für monetarisierte Kanäle tabu, SA würde unsere Videos „ansteckend“ lizenzieren. [Blend Swap FAQ](https://whatever.blendswap.com/faq) – blendswap.com war aus der Entwicklungsumgebung nicht erreichbar, daher noch keine Assets übernommen.
- **Kenney:** alle Assets CC0, auch kommerziell. [kenney.nl/support](https://kenney.nl/support)
- **Quaternius:** CC0 (laut Drittquelle; Weiterverkauf der Roh-Assets nicht erlaubt). ⚠ Lizenzdatei je Paket prüfen. [Vergleich](https://www.positioniseverything.net/compare/kenney-assets-vs-quaternius/)
- **OpenGameArt:** gemischt – nur Einträge mit CC0 nehmen.

## 4. Musik

Fremde „lizenzfreie“ Tracks können trotzdem Content-ID-Ansprüche auslösen, wenn der Komponist sie
über einen Distributor registriert hat; Musik aus der Shorts-Audiobibliothek erzeugt unsichtbare,
nicht anfechtbare Claims. [YouTube Content-ID](https://support.google.com/youtube/answer/6013276?hl=en), [Shorts-Musik](https://support.google.com/youtube/answer/13486873?hl=en), [Foxi Music](https://www.foximusic.com/blog/content-id-music-guide-monetization/)
→ `music.py` **komponiert pro Episode selbst** (Akkorde, Bass, Arpeggio, Drums mit numpy, Stimmung
bestimmt Tempo und Tonart). Kein Fremdrecht, keine Claims. Wer eigene Musik hat, legt sie in `music/`.

## 5. Hooks, Retention, interaktives Format

- Die ersten 2–3 Sekunden entscheiden; Sprache sofort beginnen, Kernversprechen in Sekunde 0–3, keine langsamen Intros. TikTok selbst rät, das Versprechen in den ersten 3 Sekunden zu zeigen. Zahlen wie „71 % entscheiden in 3 s“ sind nicht belastbar belegt. [Animoto](https://animoto.com/blog/video-marketing/why-first-3-seconds-matter), [CapCut Hook-Muster](https://www.capcut.com/create/short-form-video-hooks)
- Umsetzung: Hook ist die erste gesprochene Zeile und erscheint gleichzeitig groß im Bild; jede Folge endet mit einer echten Entscheidung (kein „richtig/falsch“), beide Optionen müssen verlockend sein.
- „Choose your own adventure“ per Kommentar ist auf Instagram/Twitter seit 2014/15 belegt (@midnight „Plot Twistagram“, Twitter-Umfrage-Geschichten); TikTok bietet es nativ nur als Werbeformat („Story Selection“). Belastbare Performance-Daten fehlen. [Tubefilter 2015](https://www.tubefilter.com/2015/03/10/comedy-central-midnight-plot-twistagram-instagram-interactive-series/amp/), [TikTok Story Selection](https://ads.tiktok.com/help/article/about-interactive-add-on-story-selection?lang=en)
- **Posting-Zeiten US-Publikum (seit Umstellung auf Englisch):** Startwert **21–23 Uhr deutscher Zeit**
  (= 15–17 Uhr US-Ostküste, Mittag Westküste) – eigene Annahme, nicht recherchiert; mit eigenen Analytics nachjustieren.
- **Posting-Zeiten Deutschland:** Studien widersprechen sich; Konsens als Startwert **18–21 Uhr MEZ**, Wochenende abends stark. Danach mit eigenen Analytics (TikTok Studio → Follower-Aktivität) nachjustieren. [Metricool TikTok 2026](https://metricool.com/de/besten-zeiten-um-auf-tiktok-zu-posten/), [Iconosquare](https://www.iconosquare.com/de/blog/beste-zeit-zum-posten-auf-social-media), [Buffer](https://buffer.com/de/resources/beste-zeit-tiktok-posten)
- Standard im Studio: erste Folge 18:00, dann alle 24 h (im Dashboard änderbar). 24 h geben genug Zeit für Kommentare.

## 6. KI-Kennzeichnung & EU AI Act

- **EU AI Act Art. 50:** seit **2.8.2026** gelten die Transparenzpflichten für KI-generierte/manipulierte Inhalte (Art. 50 Abs. 2 Anbieter: maschinenlesbare Markierung; Abs. 4 Betreiber: Deepfakes offenlegen). Ein freiwilliger Verhaltenskodex wurde am 10.6.2026 veröffentlicht. [EU-Kommission FAQ Art. 50](https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act), [Code of Practice](https://digital-strategy.ec.europa.eu/en/policies/code-practice-ai-generated-content), [Orrick, Aug 2026](https://www.orrick.com/en/Insights/2026/08/EU-AI-Act-Transparency-OBLIGATIONS-for-AI-Generated-Content-Article-50)
  Unser Cartoon zeigt keine realen Personen (kein Deepfake). Die synthetische Stimme und KI-geschriebene Texte sind aber KI-unterstützt → wir kennzeichnen freiwillig und konsequent. ⚠ Keine Rechtsberatung.
- **YouTube:** Pflicht zur Offenlegung nur bei *realistischen* veränderten/synthetischen Inhalten (Feld `containsSyntheticMedia`); klar animierte Inhalte fallen nicht darunter → Feld `false`, Hinweis in der Beschreibung.
- **TikTok:** realistische KI-Inhalte müssen gekennzeichnet werden; Label beeinflusst die Verbreitung laut TikTok nicht → wir setzen `is_aigc=true`. [Hootsuite](https://blog.hootsuite.com/ai-disclosure-policy-for-tiktok/)
- **Instagram:** Label „AI info“; seit Dezember 2026 verlieren *unmarkierte realistische* KI-Beiträge die Empfehlungsfähigkeit. Die Publishing API hat dafür kein dokumentiertes Feld → Hinweis in der Caption. [TechCrunch, 2.12.2026](https://techcrunch.com/2026/12/02/instagram-cracks-down-on-undisclosed-realistic-ai-generated-content/)
- Umsetzung: Jede Caption enthält „🤖 Animiert mit KI-Unterstützung.“

## 7. Ergebnis

| Baustein | Gewählt | Upgrade-Pfad |
|---|---|---|
| Erzähler | ElevenLabs (Key) → Chatterbox (lokal, kostenlos) → Piper (thorsten/kerstin) → espeak-ng | Whisper-Wortzeiten für Chatterbox/Piper |
| Animation | prozedurales 2D in Pillow | Blender + CC0-Assets, Rhubarb Lip Sync |
| Musik | eigene numpy-Komposition | eigene Tracks in `music/` |
| YouTube | Data API, OAuth Desktop | Audit für öffentliche Uploads |
| Instagram | Graph API Resumable Upload | App Review (Advanced Access) |
| TikTok | Content Posting API (nur Stats) | Audit; Inbox-Modus als Ausweg |
