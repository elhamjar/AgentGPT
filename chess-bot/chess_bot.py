"""Spielt eine Partie gegen einen RoChess-Bot: Brett vom Bildschirm lesen, Stockfish fragen, klicken.

Nur für Partien gegen Bots, nicht gegen Menschen. Einrichtung: siehe README.md.
Abbrechen: Maus in die linke obere Bildschirmecke schieben (oder Strg+C im Terminal).
"""
import shutil
import sys
import time
from pathlib import Path

import chess
import chess.engine
import mss
import numpy as np
import pyautogui

SECONDS_PER_MOVE = 1.0

# shortcut: nur das blaue Standardbrett; bei anderem Brett-Design diese zwei Farben anpassen
LIGHT, DARK = (228, 234, 241), (96, 127, 159)


def longest_run(mask):
    """Start und Ende (exklusiv) des längsten True-Abschnitts; Lücken bis 3 Pixel (Feldgrenzen) zählen mit."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(int), [0]))))
    if not len(edges):
        return 0, 0
    starts, ends = edges[::2], edges[1::2]
    real_gap = starts[1:] - ends[:-1] > 3
    starts, ends = starts[np.append(True, real_gap)], ends[np.append(real_gap, True)]
    i = np.argmax(ends - starts)
    return int(starts[i]), int(ends[i])


def find_board(img):
    """Misst das Brett aus: (links, oben, Feldgröße) in Bildpixeln, oder None."""
    pixels = img.astype(int)
    mask = np.zeros(img.shape[:2], bool)
    for color in (LIGHT, DARK):
        mask |= np.abs(pixels - color).max(axis=2) < 30
    columns = mask.mean(axis=0)
    left, right = longest_run(columns > max(0.1, 0.3 * columns.max()))
    if right - left < 160:
        return None
    top, bottom = longest_run(mask[:, left:right].mean(axis=1) > 0.15)
    width, height = right - left, bottom - top
    if abs(width - height) > 0.03 * width:
        return None
    return left, top, (width + height) / 16


def read_occupancy(img, geometry):
    """64 Zeichen, zeilenweise von links oben: '.' leer, 'w' weiße, 'b' schwarze Figur."""
    left, top, size = geometry
    result = ""
    for row in range(8):
        for col in range(8):
            y, x = top + row * size, left + col * size
            tile = img[int(y + 0.15 * size):int(y + 0.85 * size), int(x + 0.2 * size):int(x + 0.8 * size)]
            # Weiße Figuren haben nur dunkle Umrisse (~20 %), schwarze sind ganz dunkel (>40 %).
            dark = (tile.max(axis=2) < 110).mean()
            result += "." if dark < 0.08 else "w" if dark < 0.35 else "b"
    return result


def occupancy(board, my_color):
    """Dasselbe Format wie read_occupancy, aus Sicht von my_color (eigene Figuren unten)."""
    squares = [chess.square_mirror(s) for s in chess.SQUARES]  # a8, b8, ... h1
    if my_color == chess.BLACK:
        squares.reverse()
    return "".join({None: ".", True: "w", False: "b"}[board.color_at(s)] for s in squares)


def find_move(board, seen, my_color):
    """Der legale Zug, der zur gesehenen Belegung führt, oder None.

    Die Belegung legt Start- und Zielfeld eindeutig fest, nur nicht die Umwandlungsfigur.
    shortcut: gegnerische Umwandlung gilt als Dame; Figurenform prüfen, falls Bots unterverwandeln
    """
    for move in board.legal_moves:
        if move.promotion in (None, chess.QUEEN):
            board.push(move)
            matches = occupancy(board, my_color) == seen
            board.pop()
            if matches:
                return move
    return None


def detect_start(seen):
    """(Brett, eigene Farbe), wenn Grundstellung oder erster weißer Zug zu sehen ist, sonst None."""
    for color in chess.COLORS:
        board = chess.Board()
        if occupancy(board, color) == seen:
            return board, color
        move = find_move(board, seen, color)
        if move:
            board.push(move)
            return board, color
    return None


class Screen:
    def __init__(self):
        self.capture = mss.MSS()

    def grab(self):
        pyautogui.failSafeCheck()
        return np.asarray(self.capture.grab(self.monitor))[:, :, 2::-1]

    def measure(self):
        """Sucht das Brett, zuerst auf dem Hauptbildschirm, dann auf den anderen."""
        for self.monitor in sorted(self.capture.monitors[1:], key=lambda m: not m.get("is_primary")):
            img = self.grab()
            self.geometry = find_board(img)
            # Auf Retina-Displays hat das Bild mehr Pixel als das Koordinatensystem der Maus.
            self.scale = self.monitor["width"] / img.shape[1]
            if self.geometry:
                return True
        return False

    def read(self):
        """Belegung, sobald zwei Aufnahmen übereinstimmen (keine Animation mehr läuft)."""
        previous = None
        while True:
            seen = read_occupancy(self.grab(), self.geometry)
            if seen == previous:
                return seen
            previous = seen
            time.sleep(0.12)

    def point(self, col, row):
        left, top, size = self.geometry
        return (self.monitor["left"] + (left + (col + 0.5) * size) * self.scale,
                self.monitor["top"] + (top + (row + 0.5) * size) * self.scale)

    def play(self, move, my_color, drag):
        def go(square):
            col, row = chess.square_file(square), 7 - chess.square_rank(square)
            pyautogui.moveTo(*self.point(*((col, row) if my_color == chess.WHITE else (7 - col, 7 - row))), duration=0.12)
            if sys.platform == "win32":
                # Spiele bemerken SetCursorPos oft nicht, erst eine echte relative Bewegung.
                import ctypes
                ctypes.windll.user32.mouse_event(1, 1, 0, 0, 0)
                ctypes.windll.user32.mouse_event(1, -1, 0, 0, 0)
            time.sleep(0.04)

        def button(action):
            action()
            time.sleep(0.04)

        go(move.from_square)
        button(pyautogui.mouseDown)
        if not drag:
            button(pyautogui.mouseUp)
        go(move.to_square)
        if not drag:
            button(pyautogui.mouseDown)
        button(pyautogui.mouseUp)
        pyautogui.moveTo(*self.point(8, 3.5))  # Maus neben das Brett, damit sie nichts verdeckt


def play_my_move(screen, board, my_color, move):
    """Führt den Zug aus und bestätigt ihn am Bildschirm. Trägt auch eine sofortige Antwort ein."""
    san = board.san(move)
    after = board.copy()
    after.push(move)
    while screen.read() != occupancy(board, my_color):  # nie in ein Fenster klicken, das das Brett verdeckt
        time.sleep(0.2)
    for drag in (False, True):  # erst klicken, falls das nicht wirkt: ziehen
        screen.play(move, my_color, drag)
        if move.promotion:
            print(f"\a{san}: Falls eine Auswahl erscheint, bitte {chess.piece_name(move.promotion)} anklicken.")
        deadline = time.monotonic() + (float("inf") if move.promotion else 3)
        while time.monotonic() < deadline:
            seen = screen.read()
            reply = None if seen == occupancy(after, my_color) else find_move(after, seen, my_color)
            if reply or seen == occupancy(after, my_color):
                print("Ich:   ", san)
                board.push(move)
                if reply:
                    print("Gegner:", board.san(reply))
                    board.push(reply)
                return
    sys.exit(f"Der Zug {san} kam auf dem Brett nicht an. Ich höre auf, statt zu raten.")


def wait_for_opponent(screen, board, my_color):
    warn_at = time.monotonic() + 15
    while True:
        seen = screen.read()
        move = find_move(board, seen, my_color)
        if move:
            print("Gegner:", board.san(move))
            board.push(move)
            return
        if time.monotonic() > warn_at and seen != occupancy(board, my_color):
            print("Das Brett passt zu keinem erlaubten Zug. Verdeckt etwas das Brett oder ist die Partie vorbei?")
            warn_at = float("inf")
        time.sleep(0.1)


def find_stockfish():
    folder = Path(__file__).resolve().parent
    pattern = "stockfish*.exe" if sys.platform == "win32" else "stockfish"
    local = [p for p in folder.rglob(pattern) if p.is_file()]
    path = shutil.which("stockfish") or (str(local[0]) if local else None)
    return path or sys.exit("Stockfish fehlt, siehe README.md.")


def main():
    stockfish = find_stockfish()
    input("Nur für Partien gegen Bots. Bot-Partie in RoChess starten, dann hier Enter drücken: ")
    print("Jetzt zu RoChess wechseln, es geht in 5 Sekunden los ...")
    time.sleep(5)

    screen = Screen()
    if not screen.measure():
        sys.exit("Kein Schachbrett auf dem Bildschirm gefunden.")
    start = detect_start(screen.read())
    if not start:
        sys.exit("Das ist keine Grundstellung. Bitte den Bot gleich zu Beginn der Partie starten.")
    board, my_color = start
    print("Ich spiele", "Weiß." if my_color == chess.WHITE else "Schwarz.")

    with chess.engine.SimpleEngine.popen_uci(stockfish) as engine:
        while not board.is_game_over():
            if board.turn == my_color:
                move = engine.play(board, chess.engine.Limit(time=SECONDS_PER_MOVE)).move
                play_my_move(screen, board, my_color, move)
            else:
                wait_for_opponent(screen, board, my_color)
    print("Partie beendet:", board.result())


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, pyautogui.FailSafeException):
        print("Abgebrochen.")
