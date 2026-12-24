"""Prüft die Brett-Erkennung an gezeichneten Brettern: python test_chess_bot.py"""
import chess
import numpy as np

import chess_bot as bot

LEFT, TOP, SIZE = 503, 57, 132


def draw(board, my_color):
    img = np.full((1125, 2000, 3), 30, np.uint8)
    for i, piece in enumerate(bot.occupancy(board, my_color)):
        row, col = divmod(i, 8)
        y, x = TOP + row * SIZE, LEFT + col * SIZE
        img[y:y + SIZE, x:x + SIZE] = bot.DARK if (row + col) % 2 else bot.LIGHT
        if piece != ".":
            img[y + 30:y + 120, x + 30:x + 102] = 20
            if piece == "w":
                img[y + 37:y + 113, x + 37:x + 95] = 250
        img[y + SIZE - 1, x:x + SIZE] = img[y:y + SIZE, x + SIZE - 1] = 170  # verwischte Feldgrenze
    return img


for color in chess.COLORS:
    # Grundstellung, und Weiß hat schon gezogen, bevor der Bot hinsieht
    for moves in ([], ["e4"]):
        board = chess.Board()
        for san in moves:
            board.push_san(san)
        img = draw(board, color)
        left, top, size = bot.find_board(img)
        assert abs(left - LEFT) <= 1 and abs(top - TOP) <= 1 and abs(size - SIZE) < 0.5
        assert bot.detect_start(bot.read_occupancy(img, (left, top, size))) == (board, color)

    # Jeder Zug wird wiedererkannt: Rochade, en passant, Schlagen, Umwandlung
    for fen in ("r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6 0 1", "1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1", chess.STARTING_FEN):
        board = chess.Board(fen)
        for move in board.legal_moves:
            if move.promotion in (None, chess.QUEEN):
                after = board.copy()
                after.push(move)
                assert bot.find_move(board, bot.occupancy(after, color), color) == move

assert bot.find_board(np.full((1125, 2000, 3), 30, np.uint8)) is None
assert bot.detect_start("." * 64) is None
print("ok")
