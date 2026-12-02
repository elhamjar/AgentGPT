"""Gemeinsame Bausteine: SQLite, Zufall, Einsatzprüfung, einheitlicher Embed-Stil, Basis-View für Spiele."""
import os
import random
import sqlite3
import time
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

rng = random.SystemRandom()  # kryptografisch sicherer Zufall für alle Spiele
MAX_BET = int(os.getenv("MAX_BET", "10000"))
COIN = "🪙"
Bet = app_commands.Range[int, 1, MAX_BET]

# Einheitliche Farben: Info, laufendes Spiel, Gewinn, Verlust, neutral
GOLD, BLUE, GREEN, RED, GREY = (discord.Color(c) for c in (0xF1C40F, 0x5865F2, 0x2ECC71, 0xE74C3C, 0x99AAB5))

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
CREATE TABLE IF NOT EXISTS loans (
    guild_id  INTEGER NOT NULL,
    user_id   INTEGER NOT NULL,
    debt      INTEGER NOT NULL,
    due       INTEGER NOT NULL,
    penalized INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (guild_id, user_id)
);
""")
LOAN_PENALTY = 1.5  # Säumniszuschlag, einmalig bei Fälligkeit

_DEBIT = "UPDATE users SET balance = balance - ? WHERE guild_id = ? AND user_id = ? AND balance >= ?"
_CREDIT = "UPDATE users SET balance = balance + ? WHERE guild_id = ? AND user_id = ?"


def user(g: int, u: int) -> sqlite3.Row:
    with con:
        con.execute("INSERT OR IGNORE INTO users (guild_id, user_id) VALUES (?, ?)", (g, u))
    collect(g, u)  # jede Kontoabfrage läuft am Kredithai vorbei
    return con.execute("SELECT * FROM users WHERE guild_id = ? AND user_id = ?", (g, u)).fetchone()


def collect(g: int, u: int) -> None:
    """Kredithai: überfälliger Kredit bekommt einmalig Strafzins, dann wird jedes Guthaben gepfändet."""
    loan = con.execute("SELECT * FROM loans WHERE guild_id = ? AND user_id = ?", (g, u)).fetchone()
    if not loan or time.time() < loan["due"]:
        return
    debt = loan["debt"] if loan["penalized"] else int(loan["debt"] * LOAN_PENALTY)
    with con:
        seized = min(debt, con.execute("SELECT balance FROM users WHERE guild_id = ? AND user_id = ?", (g, u)).fetchone()[0])
        con.execute("UPDATE users SET balance = balance - ? WHERE guild_id = ? AND user_id = ?", (seized, g, u))
        if seized == debt:
            con.execute("DELETE FROM loans WHERE guild_id = ? AND user_id = ?", (g, u))
        else:
            con.execute("UPDATE loans SET debt = ?, penalized = 1 WHERE guild_id = ? AND user_id = ?", (debt - seized, g, u))


def loan(g: int, u: int) -> sqlite3.Row | None:
    user(g, u)
    return con.execute("SELECT * FROM loans WHERE guild_id = ? AND user_id = ?", (g, u)).fetchone()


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


# --- Stil ---
def coins(n: int) -> str:
    """1234 -> **1.234** 🪙"""
    return f"**{n:,}**".replace(",", ".") + f" {COIN}"


def emb(title: str | None, text: str = "", color: discord.Color = GOLD, user: discord.abc.User | None = None) -> discord.Embed:
    e = discord.Embed(title=title or None, description=text or None, color=color)
    if user:
        e.set_author(name=user.display_name, icon_url=user.display_avatar.url)
    return e


def result(i: discord.Interaction, title: str, text: str, bet: int, win: int) -> discord.Embed:
    """Ergebnis-Embed aller Spiele: Farbe nach Ausgang, darunter Einsatz / Gewinn / Kontostand."""
    net = win - bet
    e = emb(title, text, GREEN if net > 0 else RED if net < 0 else GREY, i.user)
    e.add_field(name="Einsatz", value=coins(bet))
    e.add_field(name="Gewinn" if net >= 0 else "Verlust", value=("+" if net >= 0 else "−") + coins(abs(net)))
    e.add_field(name="Kontostand", value=coins(user(i.guild_id, i.user.id)["balance"]))
    return e


async def ephemeral(i: discord.Interaction, text: str, color: discord.Color = RED) -> None:
    """Kurze Meldung, die nur der Nutzer sieht (Fehler, Cooldowns, Bestätigungen)."""
    await i.response.send_message(embed=emb(None, text, color), ephemeral=True)


async def take_bet(i: discord.Interaction, bet: int) -> bool:
    """Prüft den Einsatz serverseitig und bucht ihn sofort ab. Antwortet selbst bei Fehlern."""
    if not 1 <= bet <= MAX_BET:
        await ephemeral(i, f"❌ Einsatz muss zwischen 1 und {coins(MAX_BET)} liegen.")
        return False
    if not debit(i.guild_id, i.user.id, bet):
        debt = loan(i.guild_id, i.user.id)
        await ephemeral(i, f"❌ Nicht genug Münzen. Kontostand: {coins(user(i.guild_id, i.user.id)['balance'])}"
                        + (f"\n🦈 Offene Schulden beim Kredithai: {coins(debt['debt'])}" if debt else ""))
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
        await ephemeral(i, "🚫 Das ist nicht dein Spiel.")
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
                embed=emb("⌛ Zeit abgelaufen", f"Einsatz von {coins(self.bet)} wurde erstattet.", GREY, self.inter.user),
                view=None)
