"""Lichess-Bot mit Glaspanel: spielt über die offizielle Bot-API mit voller Stockfish-Stärke."""
import json
import os
import random
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import chess
import chess.engine
import chess.svg

LICHESS = "https://lichess.org"
CLOCK_LIMIT, CLOCK_INCREMENT = 180, 2  # Bedenkzeit für selbst gesuchte Partien, in Sekunden
HERE = Path(__file__).resolve().parent
TOKEN_FILE = Path(os.environ.get("APPDATA", Path.home())) / "LichessBot" / "token.txt"
COLORS = {"square light": "#e4eaf1", "square dark": "#607f9f", "square light lastmove": "#c5bbf5",
          "square dark lastmove": "#8a86d1"}


def request(token, path, data=None, timeout=30):
    """GET, oder POST wenn data gesetzt ist. Gibt die offene Antwort zurück."""
    body = None if data is None else urllib.parse.urlencode(data).encode()
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "lichess-bot-panel"}
    return urllib.request.urlopen(urllib.request.Request(LICHESS + path, body, headers), timeout=timeout)


def stream(token, path):
    """Liest zeilenweises JSON; Lichess schickt alle paar Sekunden Leerzeilen als Lebenszeichen."""
    with request(token, path) as response:
        for line in response:
            yield json.loads(line) if line.strip() else None


def find_stockfish():
    local = [p for p in HERE.rglob("stockfish*") if p.is_file() and p.suffix == ".exe"]
    return str(local[0]) if local else shutil.which("stockfish")


class Bot:
    def __init__(self):
        self.token = ""
        self.running = False  # nimmt neue Partien an
        self.seek = True  # sucht selbst Gegner
        self.game_id = None
        self.lock = threading.Lock()
        self.thread = None
        self.board, self.color = chess.Board(), chess.WHITE
        self.message, self.opponent, self.score = "", "", None
        self.results = {"win": 0, "draw": 0, "loss": 0}

    # --- vom Panel aufgerufen ---

    def state(self):
        last = self.board.peek() if self.board.move_stack else None
        check = self.board.king(self.board.turn) if self.board.is_check() else None
        return {
            "running": self.running, "playing": bool(self.game_id), "message": self.message,
            "opponent": self.opponent, "color": "Weiß" if self.color else "Schwarz", "score": self.score,
            "results": self.results, "seek": self.seek,
            "board": chess.svg.board(self.board, orientation=self.color, lastmove=last, check=check,
                                     colors=COLORS, coordinates=False),
        }

    def saved_login(self):
        return self.login(TOKEN_FILE.read_text().strip()) if TOKEN_FILE.exists() else {"status": "none"}

    def login(self, token):
        token = token.strip()
        try:
            with request(token, "/api/account") as response:
                account = json.load(response)
        except urllib.error.HTTPError as error:
            text = "Lichess kennt diesen Token nicht." if error.code == 401 else f"Lichess meldet Fehler {error.code}."
            return {"status": "error", "message": text}
        except (OSError, ValueError):
            return {"status": "error", "message": "Lichess ist nicht erreichbar oder der Token ist ungültig."}
        self.token = token
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(token)
        if account.get("title") == "BOT":
            return {"status": "ready", "name": account["username"]}
        if account.get("count", {}).get("all", 0):
            return {"status": "error", "message": f"Mit {account['username']} wurde schon gespielt. "
                                                  "Ein Bot-Konto muss ein neues Konto ohne Partien sein."}
        return {"status": "upgrade", "name": account["username"]}

    def upgrade(self):
        try:
            request(self.token, "/api/bot/account/upgrade", {}).close()
        except urllib.error.HTTPError as error:
            return {"status": "error", "message": f"Umwandeln abgelehnt (Fehler {error.code}). "
                                                  "Hat der Token das Recht „bot:play“?"}
        except OSError:
            return {"status": "error", "message": "Lichess ist nicht erreichbar."}
        return self.login(self.token)

    def logout(self):
        TOKEN_FILE.unlink(missing_ok=True)

    def set_seek(self, seek):
        self.seek = bool(seek)

    def start(self):
        self.running = True
        self.message = "Verbinde mit Lichess"
        if not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()

    def stop(self):
        """Nimmt keine neuen Partien an; eine laufende spielt der Bot fair zu Ende."""
        self.running = False
        self.message = "Letzte Partie läuft noch" if self.game_id else "Gestoppt"

    # --- Spielbetrieb ---

    def run(self):
        path = find_stockfish()
        if not path:
            self.running, self.message = False, "Stockfish wurde nicht gefunden"
            return
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        with chess.engine.SimpleEngine.popen_uci(path, **flags) as engine:
            # Volle Stärke: alle Kerne bis auf einen, der für Windows frei bleibt.
            engine.configure({"Threads": max(1, (os.cpu_count() or 2) - 1), "Hash": 1024, "Move Overhead": 300})
            threading.Thread(target=self.seek_opponents, daemon=True).start()
            while self.running or self.game_id:
                try:
                    for event in stream(self.token, "/api/stream/event"):
                        if not self.running and not self.game_id:
                            break
                        if event:
                            self.handle(event, engine)
                        elif self.running and not self.game_id and not self.seek:
                            self.message = "Wartet auf Herausforderungen"
                except (OSError, ValueError):
                    self.message = "Verbindung unterbrochen, neuer Versuch"
                time.sleep(3)

    def handle(self, event, engine):
        if event["type"] == "gameStart":
            with self.lock:
                if self.game_id:
                    return
                self.game_id = event["game"]["gameId"]
            threading.Thread(target=self.play, args=(self.game_id, engine), daemon=True).start()
        elif event["type"] == "challenge":
            challenge = event["challenge"]
            if challenge.get("direction") == "out":
                return
            standard = challenge["variant"]["key"] == "standard" and challenge["speed"] != "correspondence"
            free = self.running and not self.game_id
            reply = "accept" if standard and free else "decline"
            data = {} if reply == "accept" else {"reason": "later" if standard else "standard"}
            self.post(f"/api/challenge/{challenge['id']}/{reply}", data)

    def post(self, path, data):
        """POST, dessen Ablehnung (Partie vorbei, Herausforderung zurückgezogen) kein Fehler ist."""
        try:
            with request(self.token, path, data) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            return {"error": error.code}

    def seek_opponents(self):
        while self.running:
            if self.game_id or not self.seek:
                time.sleep(1)
                continue
            try:
                me = self.login_name()
                bots = [b["username"] for b in stream(self.token, "/api/bot/online?nb=100") if b and b["id"] != me]
                name = random.choice(bots)
                self.message = f"Fordert {name} heraus"
                answer = self.post(f"/api/challenge/{name}", {
                    "rated": "true", "clock.limit": CLOCK_LIMIT, "clock.increment": CLOCK_INCREMENT})
                if answer.get("error") == 429:
                    self.message = "Lichess bremst neue Partien, Pause von 5 Minuten"
                    self.wait(300)
                elif "error" in answer:
                    self.wait(10)
                else:
                    self.wait(22)  # unbeantwortete Herausforderungen verfallen nach 20 Sekunden
            except (OSError, ValueError, IndexError):
                self.wait(10)

    def login_name(self):
        with request(self.token, "/api/account") as response:
            return json.load(response)["id"]

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.running and self.seek and not self.game_id:
            time.sleep(0.2)

    def play(self, game_id, engine):
        me = None
        try:
            while True:
                try:
                    me = me or self.login_name()
                    for event in stream(self.token, f"/api/bot/game/stream/{game_id}"):
                        if not event or event["type"] not in ("gameFull", "gameState"):
                            continue
                        if event["type"] == "gameFull":
                            self.color = event["white"].get("id") == me
                            other = event["black" if self.color else "white"]
                            self.opponent = f"{other.get('name', 'Unbekannt')} {other.get('rating', '')}".strip()
                            self.message, self.score = "Partie läuft", None
                            event = event["state"]
                        if self.update(game_id, event, engine):
                            return
                except urllib.error.HTTPError as error:
                    if error.code == 404:
                        return
                except (OSError, ValueError):
                    pass
                time.sleep(2)
        finally:
            self.game_id = None
            if not self.running:
                self.message = "Gestoppt"

    def update(self, game_id, state, engine):
        """Übernimmt den Spielstand und zieht, wenn der Bot dran ist. True, wenn die Partie vorbei ist."""
        board = chess.Board()
        for move in state["moves"].split():
            board.push_uci(move)
        self.board = board
        if state["status"] not in ("created", "started"):
            if state["status"] != "aborted":
                winner = state.get("winner")
                result = "draw" if not winner else "win" if (winner == "white") == self.color else "loss"
                self.results[result] += 1
                self.message = {"win": "Gewonnen", "draw": "Remis", "loss": "Verloren"}[result]
            return True
        if board.turn == self.color and not board.is_game_over():
            limit = chess.engine.Limit(white_clock=state["wtime"] / 1000, black_clock=state["btime"] / 1000,
                                       white_inc=state["winc"] / 1000, black_inc=state["binc"] / 1000)
            result = engine.play(board, limit, game=game_id, info=chess.engine.INFO_SCORE)
            if "score" in result.info:
                score = result.info["score"].pov(self.color)
                self.score = {"cp": score.score(), "mate": score.mate()}
            self.post(f"/api/bot/game/{game_id}/move/{result.move.uci()}", {})
        return False


def main():
    import webview
    bot = Bot()
    window = webview.create_window("Lichess-Bot", str(HERE / "panel.html"), width=1080, height=700,
                                   min_size=(860, 600), frameless=True, easy_drag=False, background_color="#101a2c")

    # Nur diese Funktionen darf das Panel aufrufen.
    def minimize():
        window.minimize()

    def close():
        window.destroy()

    def open_token_page():
        import webbrowser
        webbrowser.open(LICHESS + "/account/oauth/token/create?scopes[]=bot:play"
                                  "&description=Lichess-Bot")

    window.expose(bot.state, bot.saved_login, bot.login, bot.upgrade, bot.logout, bot.set_seek, bot.start, bot.stop,
                  minimize, close, open_token_page)
    webview.start()
    os._exit(0)  # der Stockfish-Thread würde das Programm sonst nach dem Schließen offen halten


if __name__ == "__main__":
    main()
