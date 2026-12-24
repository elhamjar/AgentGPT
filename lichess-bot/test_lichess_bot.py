"""Spielt gegen ein nachgebautes Lichess: python test_lichess_bot.py (braucht Stockfish)"""
import json
import random
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import chess

import lichess_bot as lb

random.seed(1)
games, events, log = {}, [], []
account = {"id": "me", "username": "Me", "count": {"all": 0}}


def start_game(me_white):
    game_id = f"g{len(games)}"
    games[game_id] = {"board": chess.Board(), "white": me_white}
    events.append({"type": "gameStart", "game": {"gameId": game_id}})


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode() + b"\n")

    def do_GET(self):
        if self.headers["Authorization"] != "Bearer good":
            return self.send({}, 401)
        if self.path == "/api/account":
            return self.send(account)
        if self.path.startswith("/api/bot/online"):
            return self.send({"id": "other", "username": "Other"})
        self.send_response(200)
        self.end_headers()
        try:
            if self.path == "/api/stream/event":
                while True:
                    self.wfile.write(json.dumps(events.pop(0)).encode() + b"\n" if events else b"\n")
                    time.sleep(0.1)
            game, first, seen = games[self.path.split("/")[-1]], True, None
            while True:
                board = game["board"]
                if board.turn != game["white"] and not board.is_game_over():
                    board.push(random.choice(list(board.legal_moves)))
                if len(board.move_stack) != seen:
                    seen, over = len(board.move_stack), board.is_game_over()
                    state = {"type": "gameState", "moves": " ".join(m.uci() for m in board.move_stack),
                             "wtime": 5000, "btime": 5000, "winc": 0, "binc": 0, "status": "mate" if over else "started"}
                    if over and board.outcome().winner is not None:
                        state["winner"] = "white" if board.outcome().winner else "black"
                    me, other = {"id": "me", "name": "Me"}, {"id": "other", "name": "Other", "rating": 2800}
                    full = {"type": "gameFull", "white": me if game["white"] else other,
                            "black": other if game["white"] else me, "state": state}
                    self.wfile.write(json.dumps(full if first else state).encode() + b"\n")
                    first = False
                    if over:
                        return
                time.sleep(0.01)
        except OSError:
            pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"] or 0))
        parts = self.path.split("/")
        log.append(self.path)
        if "upgrade" in self.path:
            account["title"] = "BOT"
        elif "move" in parts:
            games[parts[4]]["board"].push_uci(parts[-1])
        elif parts[-1] in ("accept", "Other"):
            start_game(me_white=parts[-1] == "accept")
        self.send({"id": "c9"})


server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
lb.LICHESS = f"http://127.0.0.1:{server.server_port}"
lb.TOKEN_FILE = Path(tempfile.mkdtemp()) / "token.txt"


def wait_for(condition):
    end = time.monotonic() + 50
    while not condition():
        assert time.monotonic() < end, (bot.state()["message"], bot.results, log[-3:])
        time.sleep(0.05)


bot = lb.Bot()
assert bot.login("bad")["status"] == "error" and not lb.TOKEN_FILE.exists()
assert bot.login("good")["status"] == "upgrade"
account["count"]["all"] = 5
assert bot.login("good")["status"] == "error"  # schon benutztes Konto
account["count"]["all"] = 0
assert bot.upgrade()["status"] == "ready"

# Herausforderungen: Variante ablehnen, Standard annehmen und gewinnen
bot.set_seek(False)
bot.start()
for challenge_id, variant in (("c1", "atomic"), ("c2", "standard")):
    events.append({"type": "challenge", "challenge": {"id": challenge_id, "speed": "blitz", "variant": {"key": variant}}})
wait_for(lambda: bot.results["win"] == 1)
assert "/api/challenge/c1/decline" in log and "/api/challenge/c2/accept" in log

# Auto-Queue: sucht selbst weiter; Stopp spielt die laufende Partie zu Ende und startet keine neue
bot.set_seek(True)
wait_for(lambda: bot.results["win"] == 2)
wait_for(lambda: bot.game_id)
bot.stop()
wait_for(lambda: not bot.game_id)
count = len(games)
time.sleep(2)
assert len(games) == count and sum(bot.results.values()) == count, bot.results
print("ok", bot.results)
