import time

import discord
from discord import app_commands
from discord.ext import commands

import core
from core import COIN, con, emb, rng

DAY, HOUR = 86400, 3600
DAILY_BASE, STREAK_BONUS, STREAK_CAP = 100, 25, 10  # max. 100 + 25*10 = 350 pro Tag
WORK_MIN, WORK_MAX = 40, 120
TITLES = {"Glückspilz": 1_000, "High Roller": 5_000, "Casino-Legende": 25_000}


def shop_items(guild: discord.Guild) -> list[tuple[str, str, int]]:
    """(Schlüssel, Anzeigename, Preis) – Titel fest im Code, Rollen pro Server in der DB."""
    items = [(f"t:{name}", f"Titel „{name}“", price) for name, price in TITLES.items()]
    for row in con.execute("SELECT role_id, price FROM shop_roles WHERE guild_id = ? ORDER BY price", (guild.id,)):
        if role := guild.get_role(row["role_id"]):
            items.append((f"r:{role.id}", f"Rolle @{role.name}", row["price"]))
    return items


class Economy(commands.Cog):
    # Cooldowns: Lesen und Schreiben ohne await dazwischen, daher kein Doppel-Claim möglich.
    @app_commands.command(description="Tägliche Belohnung abholen – mit Streak-Bonus")
    async def daily(self, i: discord.Interaction):
        row, now = core.user(i.guild_id, i.user.id), int(time.time())
        if now < row["last_daily"] + DAY:
            return await i.response.send_message(f"⏳ Wieder verfügbar <t:{row['last_daily'] + DAY}:R>.", ephemeral=True)
        streak = row["streak"] + 1 if now < row["last_daily"] + 2 * DAY else 1
        reward = DAILY_BASE + STREAK_BONUS * min(streak - 1, STREAK_CAP)
        with con:
            con.execute("UPDATE users SET balance = balance + ?, last_daily = ?, streak = ? WHERE guild_id = ? AND user_id = ?",
                        (reward, now, streak, i.guild_id, i.user.id))
        await i.response.send_message(embed=emb("📅 Tägliche Belohnung", f"+**{reward}** {COIN}\n🔥 Streak: **{streak}** Tag(e)"))

    @app_commands.command(description="Arbeiten und Münzen verdienen (Cooldown 1 Stunde)")
    async def arbeiten(self, i: discord.Interaction):
        row, now = core.user(i.guild_id, i.user.id), int(time.time())
        if now < row["last_work"] + HOUR:
            return await i.response.send_message(f"⏳ Wieder arbeiten <t:{row['last_work'] + HOUR}:R>.", ephemeral=True)
        pay = rng.randint(WORK_MIN, WORK_MAX)
        with con:
            con.execute("UPDATE users SET balance = balance + ?, last_work = ? WHERE guild_id = ? AND user_id = ?",
                        (pay, now, i.guild_id, i.user.id))
        job = rng.choice(["Pizza ausgeliefert", "Code gereviewt", "Rasen gemäht", "Kaffee gekocht", "Server neu gestartet"])
        await i.response.send_message(embed=emb("💼 Arbeit", f"{job} und **{pay}** {COIN} verdient."))

    @app_commands.command(description="Kontostand und Rang anzeigen")
    async def konto(self, i: discord.Interaction, user: discord.Member | None = None):
        member = user or i.user
        row = core.user(i.guild_id, member.id)
        rank = con.execute("SELECT COUNT(*) + 1 FROM users WHERE guild_id = ? AND balance > ?",
                           (i.guild_id, row["balance"])).fetchone()[0]
        e = emb(f"🏦 Konto von {member.display_name}", f"**{row['balance']}** {COIN}\n🏆 Rang **#{rank}** auf dem Server")
        if row["title"]:
            e.add_field(name="Titel", value=row["title"])
        e.add_field(name="Daily-Streak", value=f"🔥 {row['streak']}")
        await i.response.send_message(embed=e)

    @app_commands.command(description="Münzen an jemanden schicken")
    async def geben(self, i: discord.Interaction, user: discord.Member, betrag: app_commands.Range[int, 1]):
        if betrag < 1 or user.bot or user.id == i.user.id:
            return await i.response.send_message("Ungültiger Empfänger oder Betrag.", ephemeral=True)
        if not core.transfer(i.guild_id, i.user.id, user.id, betrag):
            return await i.response.send_message("Nicht genug Münzen.", ephemeral=True)
        await i.response.send_message(embed=emb("💸 Überweisung", f"{i.user.mention} → {user.mention}: **{betrag}** {COIN}"))

    @app_commands.command(description="Top 10 des Servers")
    async def top(self, i: discord.Interaction):
        rows = con.execute("SELECT user_id, balance, title FROM users WHERE guild_id = ? AND balance > 0 "
                           "ORDER BY balance DESC LIMIT 10", (i.guild_id,)).fetchall()
        medals = ["🥇", "🥈", "🥉"]
        lines = [f"{medals[n] if n < 3 else f'**{n + 1}.**'} <@{r['user_id']}> — {r['balance']} {COIN}"
                 + (f" · *{r['title']}*" if r["title"] else "") for n, r in enumerate(rows)]
        await i.response.send_message(embed=emb("🏆 Top 10", "\n".join(lines) or "Noch niemand hat Münzen."))

    @app_commands.command(description="Rollen und Titel, die man kaufen kann")
    async def shop(self, i: discord.Interaction):
        lines = [f"`{price:>6}` {COIN} · {label}" for _, label, price in shop_items(i.guild)]
        await i.response.send_message(embed=emb("🛒 Shop", "\n".join(lines) + "\n\nKaufen mit `/kaufen`."))

    @app_commands.command(description="Etwas aus dem Shop kaufen")
    async def kaufen(self, i: discord.Interaction, artikel: str):
        item = next((it for it in shop_items(i.guild) if it[0] == artikel), None)
        if not item:
            return await i.response.send_message("Unbekannter Artikel – siehe `/shop`.", ephemeral=True)
        key, label, price = item
        g, u = i.guild_id, i.user.id
        if key.startswith("t:"):
            if core.user(g, u)["title"] == key[2:]:
                return await i.response.send_message("Diesen Titel trägst du schon.", ephemeral=True)
            if not core.debit(g, u, price):
                return await i.response.send_message("Nicht genug Münzen.", ephemeral=True)
            with con:
                con.execute("UPDATE users SET title = ? WHERE guild_id = ? AND user_id = ?", (key[2:], g, u))
        else:
            role = i.guild.get_role(int(key[2:]))
            if role in i.user.roles:
                return await i.response.send_message("Diese Rolle hast du schon.", ephemeral=True)
            if not core.debit(g, u, price):
                return await i.response.send_message("Nicht genug Münzen.", ephemeral=True)
            try:
                await i.user.add_roles(role, reason="Shop-Kauf")
            except discord.HTTPException:
                core.credit(g, u, price)
                return await i.response.send_message(
                    "Ich darf diese Rolle nicht vergeben (Rechte/Rollen-Reihenfolge prüfen). Münzen erstattet.", ephemeral=True)
        await i.response.send_message(embed=emb("🛍️ Gekauft", f"{label} für **{price}** {COIN}"))

    @kaufen.autocomplete("artikel")
    async def _artikel(self, i: discord.Interaction, current: str):
        return [app_commands.Choice(name=f"{label} – {price} Münzen", value=key)
                for key, label, price in shop_items(i.guild) if current.lower() in label.lower()][:25]

    @app_commands.command(name="shop-rolle", description="(Admin) Rolle in den Shop stellen – Preis 0 entfernt sie")
    @app_commands.default_permissions(manage_roles=True)
    async def shop_rolle(self, i: discord.Interaction, rolle: discord.Role, preis: app_commands.Range[int, 0]):
        if not i.user.guild_permissions.manage_roles:
            return await i.response.send_message("Dafür brauchst du „Rollen verwalten“.", ephemeral=True)
        with con:
            if preis > 0:
                con.execute("INSERT OR REPLACE INTO shop_roles VALUES (?, ?, ?)", (i.guild_id, rolle.id, preis))
            else:
                con.execute("DELETE FROM shop_roles WHERE guild_id = ? AND role_id = ?", (i.guild_id, rolle.id))
        await i.response.send_message(f"{rolle.mention}: {'Preis ' + str(preis) if preis else 'aus dem Shop entfernt'}.",
                                      ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Economy())
