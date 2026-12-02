"""Spiele mit mehreren Schritten: Blackjack, Crash, Duell."""
import asyncio
import math

import discord
from discord import app_commands
from discord.ext import commands

import core
from core import BLUE, GREEN, GREY, Bet, coins, emb, ephemeral, rng

# --- Blackjack ---
NAMES = {1: "A", 11: "B", 12: "D", 13: "K"}


def new_deck() -> list[tuple[int, str]]:
    deck = [(r, s) for r in range(1, 14) for s in "♠♥♦♣"]
    rng.shuffle(deck)
    return deck


def value(hand) -> int:
    total = sum(min(r, 10) for r, _ in hand)
    return total + 10 if any(r == 1 for r, _ in hand) and total <= 11 else total


def show(hand) -> str:
    return " ".join(f"`{s}{NAMES.get(r, r)}`" for r, s in hand)


class BlackjackView(core.BetView):
    def __init__(self, inter, bet):
        super().__init__(inter, bet, timeout=120)
        self.deck = new_deck()
        self.player = [self.deck.pop(), self.deck.pop()]
        self.dealer = [self.deck.pop(), self.deck.pop()]

    def natural(self) -> tuple[str, int] | None:
        p, d = value(self.player) == 21, value(self.dealer) == 21
        if p and d:
            return "🤝 Beide haben Blackjack", self.bet
        if p:
            return "🃏 **Blackjack!** (3:2)", self.bet * 5 // 2
        if d:
            return "❌ Dealer hat Blackjack", 0
        return None

    def settle(self) -> tuple[str, int]:
        p = value(self.player)
        if p > 21:
            return "💥 Überkauft!", 0
        while value(self.dealer) < 17:  # Dealer steht auf allen 17
            self.dealer.append(self.deck.pop())
        d = value(self.dealer)
        if d > 21 or p > d:
            return "✅ **Gewonnen!**", self.bet * 2
        return ("🤝 Unentschieden", self.bet) if p == d else ("❌ Verloren", 0)

    def table(self, final=False) -> str:
        dealer = f"**Dealer** · {value(self.dealer)}\n{show(self.dealer)}" if final \
            else f"**Dealer** · ?\n{show(self.dealer[:1])} `??`"
        return f"{dealer}\n\n**Du** · {value(self.player)}\n{show(self.player)}"

    async def end(self, i: discord.Interaction | None, outcome: tuple[str, int]):
        if not self.finish():
            return i and await i.response.defer()
        text, win = outcome
        core.credit(self.inter.guild_id, self.inter.user.id, win)
        e = core.result(self.inter, "🃏 Blackjack", f"{self.table(final=True)}\n\n{text}", self.bet, win)
        if i:
            await i.response.edit_message(embed=e, view=None)
        else:
            await self.inter.edit_original_response(embed=e, view=None)

    def running(self) -> discord.Embed:
        return emb("🃏 Blackjack", f"{self.table()}\n\nEinsatz {coins(self.bet)}", BLUE, self.inter.user)

    @discord.ui.button(label="Hit", emoji="➕", style=discord.ButtonStyle.primary)
    async def hit(self, i, _):
        if self.done:
            return await i.response.defer()
        self.player.append(self.deck.pop())
        if value(self.player) >= 21:
            return await self.end(i, self.settle())
        self.double.disabled = True
        await i.response.edit_message(embed=self.running(), view=self)

    @discord.ui.button(label="Stand", emoji="✋", style=discord.ButtonStyle.secondary)
    async def stand(self, i, _):
        if self.done:
            return await i.response.defer()
        await self.end(i, self.settle())

    @discord.ui.button(label="Double", emoji="⏫", style=discord.ButtonStyle.success)
    async def double(self, i, _):
        if self.done:
            return await i.response.defer()
        if not core.debit(i.guild_id, i.user.id, self.bet):
            return await ephemeral(i, "❌ Nicht genug Münzen zum Verdoppeln.")
        self.bet *= 2
        self.player.append(self.deck.pop())
        await self.end(i, self.settle())

    async def on_timeout(self):
        await self.end(None, self.settle())  # Zeit abgelaufen = Stand


# --- Crash ---
CRASH_TICK, CRASH_GROWTH, CRASH_MAX = 1.2, 1.12, 50.0  # ~2x nach 7 s; Auto-Cashout bei 50x


def crash_point() -> float:
    """P(Crashpunkt >= m) = 0.99 / m  → 1 % Hausvorteil."""
    return max(1.0, math.floor(99 / (1 - rng.random())) / 100)


class CrashView(core.BetView):
    def __init__(self, inter, bet):
        super().__init__(inter, bet, timeout=None)
        self.m, self.win = 1.0, 0

    def cash(self) -> bool:
        if not self.finish():
            return False
        self.win = int(self.bet * self.m)
        core.credit(self.inter.guild_id, self.inter.user.id, self.win)
        return True

    @discord.ui.button(label="Auscashen", emoji="💰", style=discord.ButtonStyle.success)
    async def cashout(self, i, _):
        self.cash()
        await i.response.defer()  # die Spielschleife zeigt das Ergebnis an


# --- Duell ---
class DuelView(core.BetView):
    def __init__(self, inter, bet, opponent: discord.Member):
        super().__init__(inter, bet, owner_id=opponent.id, timeout=60)
        self.opponent = opponent

    @discord.ui.button(label="Annehmen", emoji="⚔️", style=discord.ButtonStyle.success)
    async def accept(self, i, _):
        if self.done:
            return await i.response.defer()
        if not core.debit(i.guild_id, self.opponent.id, self.bet):
            return await ephemeral(i, f"❌ Du brauchst {coins(self.bet)} zum Annehmen.")
        self.finish()
        a = b = 0
        while a == b:
            a, b = rng.randint(1, 100), rng.randint(1, 100)
        winner = self.inter.user if a > b else self.opponent
        core.credit(i.guild_id, winner.id, self.bet * 2)
        e = emb("⚔️ Duell", f"🎲 {self.inter.user.mention} würfelt **{a}**\n🎲 {self.opponent.mention} würfelt **{b}**\n\n"
                           f"🏆 {winner.mention} gewinnt {coins(self.bet * 2)}!", GREEN, winner)
        await i.response.edit_message(content=None, embed=e, view=None)

    @discord.ui.button(label="Ablehnen", emoji="✖️", style=discord.ButtonStyle.danger)
    async def decline(self, i, _):
        if not self.finish():
            return await i.response.defer()
        core.credit(i.guild_id, self.inter.user.id, self.bet)
        await i.response.edit_message(content=None, view=None, embed=emb(
            "⚔️ Duell abgelehnt", f"Einsatz von {coins(self.bet)} an {self.inter.user.mention} erstattet.", GREY))


class Tables(commands.Cog, name="🃏 Tische & PvP"):
    """Mehrstufige Spiele und Duelle gegen andere Mitglieder."""

    @app_commands.command(description="Blackjack gegen den Dealer")
    async def blackjack(self, i: discord.Interaction, einsatz: Bet):
        if not await core.take_bet(i, einsatz):
            return
        v = BlackjackView(i, einsatz)
        if nat := v.natural():
            v.finish()
            core.credit(i.guild_id, i.user.id, nat[1])
            return await i.response.send_message(
                embed=core.result(i, "🃏 Blackjack", f"{v.table(final=True)}\n\n{nat[0]}", einsatz, nat[1]))
        await i.response.send_message(embed=v.running(), view=v)

    @app_commands.command(description="Der Multiplikator steigt – cashe aus, bevor es crasht!")
    async def crash(self, i: discord.Interaction, einsatz: Bet):
        if not await core.take_bet(i, einsatz):
            return
        point, v = crash_point(), CrashView(i, einsatz)
        running = lambda: emb("📈 Crash", f"# 🚀 {v.m:.2f}x\nJetzt auscashen: {coins(int(einsatz * v.m))}", BLUE, i.user)
        await i.response.send_message(embed=running(), view=v)
        while not v.done:
            try:
                await asyncio.wait_for(v.wait(), CRASH_TICK)  # endet sofort beim Auscashen
            except asyncio.TimeoutError:
                pass
            if v.done:
                break
            nxt = round(v.m * CRASH_GROWTH, 2)
            if nxt >= point:
                v.finish()
                break
            v.m = nxt
            if v.m >= CRASH_MAX:
                v.cash()
                break
            await i.edit_original_response(embed=running())
        text = (f"# 💰 {v.m:.2f}x\nAusgecasht – gecrasht wäre es bei **{point:.2f}x**" if v.win
                else f"# 💥 {point:.2f}x\nGecrasht!")
        await i.edit_original_response(embed=core.result(i, "📈 Crash", text, einsatz, v.win), view=None)

    @app_commands.command(description="Fordere jemanden zum Würfel-Duell heraus")
    async def duell(self, i: discord.Interaction, user: discord.Member, einsatz: Bet):
        if user.bot or user.id == i.user.id:
            return await ephemeral(i, "❌ Such dir einen echten Gegner.")
        if not await core.take_bet(i, einsatz):
            return
        await i.response.send_message(user.mention, view=DuelView(i, einsatz, user), embed=emb(
            "⚔️ Duell", f"{i.user.mention} fordert {user.mention} heraus!\n\nEinsatz: {coins(einsatz)} pro Person\n"
                       f"Höherer Wurf (1–100) gewinnt alles · läuft ab <t:{int(discord.utils.utcnow().timestamp()) + 60}:R>",
            BLUE, i.user))


async def setup(bot: commands.Bot):
    await bot.add_cog(Tables())
