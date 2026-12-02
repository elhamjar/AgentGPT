"""Selbsttest ohne Discord-Verbindung: python test_core.py"""
import itertools
import math
import os
from fractions import Fraction

os.environ["DB_PATH"] = ":memory:"
import core  # noqa: E402
from cogs.casino import OUTSIDE, WEIGHTS, hl_mult, parse_roulette, roulette_return, slots_return  # noqa: E402
from cogs.tables import crash_point, value  # noqa: E402

# Roulette: jede Wette hat beim europäischen Rad den Erwartungswert 36/37
for bet in [*OUTSIDE, *map(str, range(37))]:
    assert Fraction(sum(roulette_return(bet, n) for n in range(37)), 37) == Fraction(36, 37), bet
assert parse_roulette(" Rot ") == "rot" and parse_roulette("07") == "7" and parse_roulette("37") is None
assert parse_roulette("-1") is None and parse_roulette("blau") is None

# Slots: exakte Auszahlungsquote unter 100 %
total = sum(WEIGHTS.values())
rtp = sum(slots_return(r) * math.prod(WEIGHTS[s] for s in r) for r in itertools.product(WEIGHTS, repeat=3)) / total**3
assert 0.9 < rtp < 1, rtp

# High-Low: kein Tipp mit positivem Erwartungswert
for card in range(2, 15):
    for higher in (True, False):
        wins = 14 - card if higher else card - 2
        assert wins / 13 * hl_mult(card, higher) < 1

# Blackjack-Handwerte
assert value([(1, "♠"), (13, "♥")]) == 21
assert value([(1, "♠"), (1, "♥"), (9, "♦")]) == 21
assert value([(10, "♠"), (10, "♥"), (5, "♦")]) == 25

# Crash: P(>= 2x) ≈ 0.495
assert 0.47 < sum(crash_point() >= 2 for _ in range(50_000)) / 50_000 < 0.52

# Konto: kein Minus, Überweisung atomar
core.credit(1, 1, 100)
assert not core.debit(1, 1, 101) and core.debit(1, 1, 40)
assert core.transfer(1, 1, 2, 60) and not core.transfer(1, 1, 2, 1)
assert core.user(1, 1)["balance"] == 0 and core.user(1, 2)["balance"] == 60
# Kredithai: überfälliger Kredit -> +50 % Strafzins einmalig, dann Pfändung bis alles bezahlt ist
core.credit(1, 3, 100)
core.con.execute("INSERT INTO loans (guild_id, user_id, debt, due) VALUES (1, 3, 1000, 0)")
assert core.user(1, 3)["balance"] == 0 and core.loan(1, 3)["debt"] == 1400  # 1500 - 100 gepfändet
core.credit(1, 3, 2000)
assert core.user(1, 3)["balance"] == 600 and core.loan(1, 3) is None
core.con.execute("INSERT INTO loans (guild_id, user_id, debt, due) VALUES (1, 4, 1000, 9999999999)")
core.credit(1, 4, 500)
assert core.user(1, 4)["balance"] == 500 and core.loan(1, 4)["debt"] == 1000  # vor Fälligkeit: keine Pfändung
print(f"ok (Slots-RTP {rtp:.1%})")
