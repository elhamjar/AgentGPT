# Lichess-Bot

Spielt auf [Lichess](https://lichess.org) über die offizielle Bot-API mit voller Stockfish-Stärke, in einem Glaspanel. Alle Gegner sehen das Bot-Zeichen.

1. Ein **neues** Lichess-Konto anlegen und damit keine Partie spielen. Die Umwandlung zum Bot-Konto ist endgültig.
2. `Lichess-Bot.exe` starten, „Token auf Lichess erstellen“ anklicken und den Token (Recht `bot:play`) im Panel einfügen.
3. „Endgültig umwandeln“, dann „Start“.

Der Bot nimmt Herausforderungen im normalen Schach an und fordert auf Wunsch nach jeder Partie den nächsten Bot heraus (3+2, gewertet). Der Token liegt unverschlüsselt in `%APPDATA%\LichessBot\token.txt`; „Anderes Konto verwenden“ löscht ihn dort.

EXE bauen (Windows, `stockfish*.exe` liegt in diesem Ordner):

```bash
python -m pip install chess pywebview pyinstaller
python -m PyInstaller --onefile --windowed --name Lichess-Bot --add-data "panel.html;." --add-binary "stockfish*.exe;." --distpath . lichess_bot.py
```

Test: `python test_lichess_bot.py`
