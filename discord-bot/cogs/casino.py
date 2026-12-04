"""Schnelle Spiele: Roulette, Slots, Münzwurf, High-Low."""
import asyncio

import discord
from discord import app_commands
from discord.ext import commands

import core
from core import BLUE, Bet, coins, emb, ephemeral, rng

# --- Roulette (europäisch, eine Null) ---
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
# Wette -> (Rückzahlung als Vielfaches des Einsatzes, Gewinnbedingung). Die 0 verliert alle Außenwetten.
OUTSIDE = {
    "rot": (2, lambda n: n in RED), "schwarz": (2, lambda n: n not in RED),
    "gerade": (2, lambda n: n % 2 == 0), "ungerade": (2, lambda n: n % 2 == 1),
    "1-18": (2, lambda n: n <= 18), "19-36": (2, lambda n: n >= 19),
    "1-12": (3, lambda n: n <= 12), "13-24": (3, lambda n: 13 <= n <= 24), "25-36": (3, lambda n: n >= 25),
}


def parse_roulette(s: str) -> str | None:
    s = s.strip().lower()
    if s in OUTSIDE:
        return s
    if s.isdigit() and int(s) <= 36:
        return str(int(s))
    return None


def roulette_return(bet: str, n: int) -> int:
    if bet.isdigit():
        return 36 if int(bet) == n else 0  # Plein 35:1
    mult, wins = OUTSIDE[bet]
    return mult if n != 0 and wins(n) else 0


def pocket(n: int) -> str:
    return f"{'🟢' if n == 0 else '🔴' if n in RED else '⚫'} {n}"


# --- Slots ---
WEIGHTS = {"🍒": 30, "🍋": 25, "🔔": 20, "⭐": 15, "💎": 8, "7️⃣": 2}
PAY3 = {"🍒": 5, "🍋": 8, "🔔": 12, "⭐": 25, "💎": 75, "7️⃣": 500}


def spin() -> list[str]:
    return rng.choices(list(WEIGHTS), weights=list(WEIGHTS.values()), k=3)


def slots_return(reels: list[str]) -> float:
    a, b, c = reels
    if a == b == c:
        return PAY3[a]
    return 1 if a == b or b == c or a == c else 0  # Paar = Einsatz zurück


# --- High-Low (Karten 2..14, Ass hoch, Gleichstand verliert) ---
HL_EDGE = 0.97
FACES = {11: "B", 12: "D", 13: "K", 14: "A"}


def hl_mult(card: int, higher: bool) -> float:
    wins = 14 - card if higher else card - 2
    return round(HL_EDGE * 13 / wins, 2) if wins else 0


def card_str(v: int) -> str:
    return f"{rng.choice('♠♥♦♣')}{FACES.get(v, v)}"


class Again(discord.ui.View):
    """„Nochmal“-Button: startet dasselbe Spiel mit gleichem Einsatz neu; verschwindet nach Ablauf."""

    def __init__(self, inter: discord.Interaction, play):
        super().__init__(timeout=120)
        self.inter, self.play = inter, play

    async def interaction_check(self, i: discord.Interaction) -> bool:
        if i.user.id == self.inter.user.id:
            return True
        await ephemeral(i, "🚫 Starte dein eigenes Spiel mit dem Slash-Command.")
        return False

    async def on_timeout(self):
        await self.inter.edit_original_response(view=None)

    @discord.ui.button(label="Nochmal", emoji="🔁", style=discord.ButtonStyle.primary)
    async def again(self, i: discord.Interaction, _):
        self.stop()
        await self.play(i)
        await i.message.edit(view=None)


class CoinView(core.BetView):
    async def pick(self, i: discord.Interaction, side: str):
        if not self.finish():
            return await i.response.defer()
        res = rng.choice(["Kopf", "Zahl"])
        win = self.bet * 2 if res == side else 0
        core.credit(i.guild_id, i.user.id, win)
        icon = {"Kopf": "👑", "Zahl": "🔢"}
        text = f"# {icon[res]} {res}\nDein Tipp: {icon[side]} **{side}**"
        await i.response.edit_message(embed=core.result(i, "🪙 Münzwurf", text, self.bet, win), view=None)

    @discord.ui.button(label="Kopf", emoji="👑", style=discord.ButtonStyle.primary)
    async def kopf(self, i, _):
        await self.pick(i, "Kopf")

    @discord.ui.button(label="Zahl", emoji="🔢", style=discord.ButtonStyle.primary)
    async def zahl(self, i, _):
        await self.pick(i, "Zahl")


class HighLowView(core.BetView):
    def __init__(self, inter, bet):
        super().__init__(inter, bet)
        self.card = rng.randint(2, 14)
        self.shown = card_str(self.card)
        for btn, higher in ((self.hoeher, True), (self.tiefer, False)):
            m = hl_mult(self.card, higher)
            btn.label += f" ×{m}" if m else ""
            btn.disabled = not m

    async def guess(self, i: discord.Interaction, higher: bool):
        if not self.finish():
            return await i.response.defer()
        nxt = rng.randint(2, 14)
        ok = nxt > self.card if higher else nxt < self.card
        win = int(self.bet * hl_mult(self.card, higher)) if ok else 0
        core.credit(i.guild_id, i.user.id, win)
        text = f"# {self.shown} ➜ {card_str(nxt)}\nDein Tipp: **{'⬆️ höher' if higher else '⬇️ tiefer'}**"
        await i.response.edit_message(embed=core.result(i, "🃏 High-Low", text, self.bet, win), view=None)

    @discord.ui.button(label="Höher", emoji="⬆️", style=discord.ButtonStyle.success)
    async def hoeher(self, i, _):
        await self.guess(i, True)

    @discord.ui.button(label="Tiefer", emoji="⬇️", style=discord.ButtonStyle.danger)
    async def tiefer(self, i, _):
        await self.guess(i, False)


class Casino(commands.Cog, name="🎰 Casino"):
    """Schnelle Glücksspiele gegen die Bank."""

    @app_commands.command(description="Europäisches Roulette (0–36)")
    @app_commands.describe(wette="rot, schwarz, gerade, ungerade, 1-18, 19-36, 1-12, 13-24, 25-36 oder Zahl 0–36")
    async def roulette(self, i: discord.Interaction, einsatz: Bet, wette: str):
        bet = parse_roulette(wette)
        if bet is None:
            return await ephemeral(i, "❌ Ungültige Wette. Erlaubt: " + ", ".join(f"`{o}`" for o in OUTSIDE)
                                   + " oder eine Zahl `0`–`36`.")
        if not await core.take_bet(i, einsatz):
            return
        n = rng.randint(0, 36)
        win = einsatz * roulette_return(bet, n)
        core.credit(i.guild_id, i.user.id, win)
        tip = pocket(int(bet)) if bet.isdigit() else bet
        await i.response.send_message(
            embed=core.result(i, "🎡 Roulette", f"# {pocket(n)}\nDeine Wette: **{tip}**", einsatz, win),
            view=Again(i, lambda j: self.roulette.callback(self, j, einsatz, wette)))

    @roulette.autocomplete("wette")
    async def _wette(self, i: discord.Interaction, current: str):
        opts = [*OUTSIDE, *map(str, range(37))]
        return [app_commands.Choice(name=o, value=o) for o in opts if o.startswith(current.strip().lower())][:25]

    @app_commands.command(description="Spielautomat mit drei Walzen")
    async def slots(self, i: discord.Interaction, einsatz: Bet):
        if not await core.take_bet(i, einsatz):
            return
        reels = spin()
        win = int(einsatz * slots_return(reels))
        core.credit(i.guild_id, i.user.id, win)  # sofort gutschreiben, die Animation ist nur Show
        spinning = lambda shown: emb("🎰 Slots", "# " + " ".join(shown) + "\nDie Walzen drehen …", BLUE, i.user)
        await i.response.send_message(embed=spinning(["🌀"] * 3))
        for k in range(1, 3):
            await asyncio.sleep(0.8)
            await i.edit_original_response(embed=spinning(reels[:k] + ["🌀"] * (3 - k)))
        await asyncio.sleep(0.8)
        verdict = ("🎉 **Jackpot!**" if reels[0] == reels[1] == reels[2]
                   else "Paar – Einsatz zurück" if win else "Leider nichts.")
        await i.edit_original_response(embed=core.result(i, "🎰 Slots", "# " + " ".join(reels) + "\n" + verdict, einsatz, win),
                                       view=Again(i, lambda j: self.slots.callback(self, j, einsatz)))

    @app_commands.command(description="Kopf oder Zahl – doppelt oder nichts")
    async def muenzwurf(self, i: discord.Interaction, einsatz: Bet):
        if not await core.take_bet(i, einsatz):
            return
        await i.response.send_message(embed=emb("🪙 Münzwurf", f"Einsatz {coins(einsatz)}\nWähle eine Seite!", BLUE, i.user),
                                      view=CoinView(i, einsatz))

    @app_commands.command(description="Ist die nächste Karte höher oder tiefer?")
    async def highlow(self, i: discord.Interaction, einsatz: Bet):
        if not await core.take_bet(i, einsatz):
            return
        v = HighLowView(i, einsatz)
        await i.response.send_message(view=v, embed=emb(
            "🃏 High-Low", f"# {v.shown}\nEinsatz {coins(einsatz)} · Höher oder tiefer? Gleich = verloren.", BLUE, i.user))


async def setup(bot: commands.Bot):
    await bot.add_cog(Casino())
