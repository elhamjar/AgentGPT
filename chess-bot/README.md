# RoChess-Bot

Spielt in RoChess (Roblox) eine Partie **gegen Bots** für dich. Er sucht das Brett auf dem Bildschirm (zuerst auf dem Hauptbildschirm), misst es aus, erkennt deine Farbe und zieht mit der Maus, was Stockfish vorschlägt.

Nicht gegen Menschen benutzen: Das ist Betrug am Gegner. Ob Roblox oder RoChess Mausautomatisierung gegen Bots erlauben, ist nicht geklärt; Benutzung auf eigenes Risiko.

## Einrichten

1. [Python](https://www.python.org/downloads/) installieren.
2. Im Terminal in diesem Ordner:

   ```bash
   python -m pip install chess mss numpy pyautogui
   ```

3. [Stockfish herunterladen](https://stockfishchess.org/download/) und in diesen Ordner entpacken (Mac: `brew install stockfish`).
4. Nur Mac: dem Terminal unter Datenschutz & Sicherheit „Bildschirmaufnahme“ und „Bedienungshilfen“ erlauben.

## Spielen

1. In RoChess über **Bots** eine normale Partie starten, mit dem blauen Standardbrett.
2. Starten, Enter drücken und innerhalb von 5 Sekunden zu RoChess wechseln:

   ```bash
   python chess_bot.py
   ```

Erst starten, wenn die Partie läuft: Die Startseite zeigt immer ein Brett mit Weiß unten.

**Abbrechen:** Maus in die linke obere Bildschirmecke schieben.

Bei einer Bauernumwandlung wählst du die Figur selbst, falls RoChess eine Auswahl zeigt. Die Bedenkzeit steht oben in `chess_bot.py` (`SECONDS_PER_MOVE`).
