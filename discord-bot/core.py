"""Gemeinsame Bausteine: SQLite, Zufall, Einsatzprüfung, Basis-View für Spiele."""
import os
import random
import sqlite3
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

rng = random.SystemRandom()  # kryptografisch sicherer Zufall für alle Spiele
MAX_BET = int(os.getenv("MAX_BET", "10000"))
COIN = "🪙"
Bet = app_commands.Range[int, 1, MAX_BET]

# shortcut: synchrones sqlite3 blockiert den Event-Loop kurz; bei sehr großen Servern auf aiosqlite umstellen.
con = sqlite3.connect(os.getenv("DB_PATH", str(Path(__file__).with_name("bot.db"))))
con.row_factory = sqlite3.Row
con.executescript("""
CREATE TABLE IF NOT EXISTS users (
    guild_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    balance    INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
    last_daily INTEGER NOT NULL DEFAULT 0,
    streak     INTEGER NOT NULL DEFAULT 0,
    last_work  INTEGER NOT NULL DEFAULT 0,
    title      TEXT,
    PRIMARY KEY (guild_id, user_id)
);
CREATE TABLE IF NOT EXISTS shop_roles (
    guild_id INTEGER NOT NULL,
    role_id  INTEGER NOT NULL,
    price    INTEGER NOT NULL,
    PRIMARY KEY (guild_id, role_id)
);
""")

_DEBIT = "UPDATE users SET balance = balance - ? WHERE guild_id = ? AND user_id = ? AND balance >= ?"
_CREDIT = "UPDATE users SET balance = balance + ? WHERE guild_id = ? AND user_id = ?"


def user(g: int, u: int) -> sqlite3.Row:
    with con:
        con.execute("INSERT OR IGNORE INTO users (guild_id, user_id) VALUES (?, ?)", (g, u))
    return con.execute("SELECT * FROM users WHERE guild_id = ? AND user_id = ?", (g, u)).fetchone()


def credit(g: int, u: int, amount: int) -> None:
    if amount:
        user(g, u)
        with con:
            con.execute(_CREDIT, (amount, g, u))


def debit(g: int, u: int, amount: int) -> bool:
    """Bucht nur ab, wenn genug Guthaben da ist – Prüfung und Abbuchung in einem UPDATE."""
    user(g, u)
    with con:
        return con.execute(_DEBIT, (amount, g, u, amount)).rowcount == 1


def transfer(g: int, src: int, dst: int, amount: int) -> bool:
    user(g, src), user(g, dst)
    with con:  # beide Buchungen oder keine
        if con.execute(_DEBIT, (amount, g, src, amount)).rowcount != 1:
            return False
        con.execute(_CREDIT, (amount, g, dst))
    return True


def emb(title: str, text: str = "", color: discord.Color = discord.Color.gold()) -> discord.Embed:
    return discord.Embed(title=title, description=text, color=color)


def result(i: discord.Interaction, title: str, text: str, bet: int, win: int) -> discord.Embed:
    color = discord.Color.green() if win > bet else discord.Color.red() if win < bet else discord.Color.light_grey()
    e = emb(title, text, color)
    net = win - bet
    e.set_footer(text=f"Einsatz {bet} · Auszahlung {win} · {net:+d} · Kontostand {user(i.guild_id, i.user.id)['balance']}")
    return e


async def take_bet(i: discord.Interaction, bet: int) -> bool:
    """Prüft den Einsatz serverseitig und bucht ihn sofort ab. Antwortet selbst bei Fehlern."""
    if not 1 <= bet <= MAX_BET:
        await i.response.send_message(f"Einsatz muss zwischen 1 und {MAX_BET} {COIN} liegen.", ephemeral=True)
        return False
    if not debit(i.guild_id, i.user.id, bet):
        bal = user(i.guild_id, i.user.id)["balance"]
        await i.response.send_message(f"Nicht genug Münzen. Kontostand: {bal} {COIN}", ephemeral=True)
        return False
    return True


class BetView(discord.ui.View):
    """Spiel-View mit bereits abgebuchtem Einsatz. Nur `owner_id` darf klicken; Timeout erstattet den Einsatz."""

    def __init__(self, inter: discord.Interaction, bet: int, owner_id: int | None = None, timeout: float | None = 60):
        super().__init__(timeout=timeout)
        self.inter, self.bet, self.done = inter, bet, False
        self.owner_id = owner_id or inter.user.id

    async def interaction_check(self, i: discord.Interaction) -> bool:
        if i.user.id == self.owner_id:
            return True
        await i.response.send_message("Das ist nicht dein Spiel.", ephemeral=True)
        return False

    def finish(self) -> bool:
        """True genau beim ersten Aufruf – verhindert doppelte Auszahlung bei Doppelklick."""
        if self.done:
            return False
        self.done = True
        self.stop()
        return True

    async def on_timeout(self) -> None:
        if self.finish():
            credit(self.inter.guild_id, self.inter.user.id, self.bet)
            await self.inter.edit_original_response(
                embed=emb("⌛ Zeit abgelaufen", f"Einsatz von {self.bet} {COIN} wurde erstattet."), view=None)
