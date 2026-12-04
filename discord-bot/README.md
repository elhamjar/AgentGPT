# Casino- & Economy-Bot (discord.py)

Slash-Command-Bot mit virtueller Währung, Shop und Casino-Spielen. Daten liegen in einer SQLite-Datei (`bot.db`).

## Start in 3 Schritten

1. **Bot anlegen:** Im [Discord Developer Portal](https://discord.com/developers/applications) eine Application mit Bot erstellen, Token kopieren.
   Einladen per OAuth2-URL mit den Scopes `bot` + `applications.commands` und der Berechtigung **Rollen verwalten** (für Shop-Rollen).
2. **Einrichten:** `pip install -r requirements.txt`, dann `.env.example` nach `.env` kopieren und `DISCORD_TOKEN` eintragen.
3. **Starten:** `python bot.py` – die Slash-Commands werden beim Start automatisch registriert.

## Befehle

`/hilfe` zeigt alle Befehle als Menü mit Kategorien (anklickbar, nur für dich sichtbar).

| Economy | |
|---|---|
| `/daily` | Tägliche Belohnung (100 + 25 pro Streak-Tag, max. 350) |
| `/arbeiten` | 40–120 Münzen, Cooldown 1 Stunde |
| `/konto [user]` | Kontostand, Rang, Titel, Streak |
| `/geben user betrag` | Münzen überweisen |
| `/top` | Top 10 des Servers |
| `/shop`, `/kaufen artikel` | Titel (fest im Code) und Rollen kaufen |
| `/shop-rolle rolle preis` | Admin: Rolle in den Shop stellen (Preis 0 = entfernen) |

| Kredithai | |
|---|---|
| `/kredit aufnehmen betrag` | 100–5.000 leihen per Vertrag-Button; 30 % Zinsen, 3 Tage Frist |
| `/kredit tilgen [betrag]` | Zurückzahlen (ohne Betrag: alles) |
| `/kredit status` | Schulden und Frist |

Bei Verzug: einmalig +50 % Strafzins, danach wird jedes Guthaben automatisch gepfändet, bis die Schuld bezahlt ist. Mit offenem Kredit ist `/geben` gesperrt.

| Casino | Quote |
|---|---|
| `/roulette einsatz wette` | Europäisch: Rot/Schwarz/Gerade/Ungerade/1-18/19-36 1:1, Dutzende 2:1, Zahl 35:1 |
| `/blackjack einsatz` | Hit/Stand/Double, Blackjack 3:2, Dealer steht auf 17 |
| `/slots einsatz` | Drei Walzen, Paar = Einsatz zurück, Dreier 5×–500× (RTP ≈ 98,5 %) |
| `/muenzwurf einsatz` | Kopf/Zahl, 1:1 |
| `/highlow einsatz` | Nächste Karte höher/tiefer, Quote nach Wahrscheinlichkeit (97 %) |
| `/crash einsatz` | Multiplikator steigt, per Button auscashen (Auto-Cashout bei 50×) |
| `/duell user einsatz` | PvP-Würfelduell, Gegner muss annehmen |

## Sicherheit

- Einsatz wird serverseitig geprüft (1 bis `MAX_BET`) und **sofort** atomar abgebucht (`UPDATE … WHERE balance >= einsatz`); die Datenbank verbietet negative Kontostände.
- Cooldowns stehen als Zeitstempel in der DB, nicht im Speicher.
- Nur der Spieler selbst kann seine Buttons drücken; Doppelklicks zahlen nicht doppelt aus.
- Läuft ein Spiel ohne Entscheidung ab, wird der Einsatz erstattet (Blackjack: automatisch „Stand“, Duell: Herausforderer bekommt Einsatz zurück).
- Zufall über `random.SystemRandom`.

## UI

Alle Antworten nutzen denselben Embed-Stil aus `core.py` (`emb`, `result`, `ephemeral`, `coins`):
blau = Spiel läuft, grün = Gewinn, rot = Verlust/Fehler, grau = neutral, gold = Info.
Spielergebnisse zeigen immer Einsatz · Gewinn/Verlust · Kontostand; Fehler und Cooldowns sieht nur der Nutzer selbst.

## Konfiguration (`.env`)

| Variable | Standard | |
|---|---|---|
| `DISCORD_TOKEN` | – | Pflicht |
| `MAX_BET` | `10000` | Maximaler Einsatz pro Spiel |
| `DB_PATH` | `bot.db` neben `core.py` | SQLite-Datei |

Selbsttest der Spielregeln und Buchungen (ohne Discord): `python test_core.py`
