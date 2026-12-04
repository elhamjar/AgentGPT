import time

import discord
from discord import app_commands
from discord.ext import commands

import core
from core import GOLD, GREEN, coins, con, emb, ephemeral, rng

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


class Economy(commands.Cog, name="💰 Wirtschaft"):
    """Münzen verdienen, verschicken und ausgeben."""

    # Cooldowns: Lesen und Schreiben ohne await dazwischen, daher kein Doppel-Claim möglich.
    @app_commands.command(description="Tägliche Belohnung abholen – mit Streak-Bonus")
    async def daily(self, i: discord.Interaction):
        row, now = core.user(i.guild_id, i.user.id), int(time.time())
        if now < row["last_daily"] + DAY:
            return await ephemeral(i, f"⏳ Dein nächstes Daily gibt es <t:{row['last_daily'] + DAY}:R>.", GOLD)
        streak = row["streak"] + 1 if now < row["last_daily"] + 2 * DAY else 1
        bonus = STREAK_BONUS * min(streak - 1, STREAK_CAP)
        with con:
            con.execute("UPDATE users SET balance = balance + ?, last_daily = ?, streak = ? WHERE guild_id = ? AND user_id = ?",
                        (DAILY_BASE + bonus, now, streak, i.guild_id, i.user.id))
        flames = min(streak, STREAK_CAP + 1)
        e = emb("📅 Tägliche Belohnung", f"+{coins(DAILY_BASE + bonus)}", GREEN, i.user)
        e.add_field(name=f"🔥 Streak: {streak} Tag(e)", value="🟧" * flames + "⬛" * (STREAK_CAP + 1 - flames), inline=False)
        e.add_field(name="Streak-Bonus", value=f"+{coins(bonus)}")
        e.add_field(name="Nächstes Daily", value=f"<t:{now + DAY}:R>")
        await i.response.send_message(embed=e)

    @app_commands.command(description="Arbeiten und Münzen verdienen (Cooldown 1 Stunde)")
    async def arbeiten(self, i: discord.Interaction):
        row, now = core.user(i.guild_id, i.user.id), int(time.time())
        if now < row["last_work"] + HOUR:
            return await ephemeral(i, f"⏳ Du kannst <t:{row['last_work'] + HOUR}:R> wieder arbeiten.", GOLD)
        pay = rng.randint(WORK_MIN, WORK_MAX)
        with con:
            con.execute("UPDATE users SET balance = balance + ?, last_work = ? WHERE guild_id = ? AND user_id = ?",
                        (pay, now, i.guild_id, i.user.id))
        job = rng.choice(["🍕 Pizza ausgeliefert", "💻 Code gereviewt", "🌱 Rasen gemäht", "☕ Kaffee gekocht",
                          "🖥️ Server neu gestartet"])
        e = emb("💼 Arbeit", f"{job}\n+{coins(pay)}", GREEN, i.user)
        e.add_field(name="Wieder arbeiten", value=f"<t:{now + HOUR}:R>")
        await i.response.send_message(embed=e)

    @app_commands.command(description="Kontostand und Rang anzeigen")
    async def konto(self, i: discord.Interaction, user: discord.Member | None = None):
        member = user or i.user
        row = core.user(i.guild_id, member.id)
        rank = con.execute("SELECT COUNT(*) + 1 FROM users WHERE guild_id = ? AND balance > ?",
                           (i.guild_id, row["balance"])).fetchone()[0]
        e = emb("🏦 Konto", f"# {row['balance']:,} {core.COIN}".replace(",", "."), GOLD, member)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="🏆 Rang", value=f"**#{rank}**")
        e.add_field(name="🔥 Streak", value=f"**{row['streak']}** Tag(e)")
        e.add_field(name="🏷️ Titel", value=f"*{row['title']}*" if row["title"] else "—")
        if debt := core.loan(i.guild_id, member.id):
            e.add_field(name="🦈 Schulden", value=coins(debt["debt"]) + (" · **überfällig**" if debt["penalized"] else ""))
        await i.response.send_message(embed=e)

    @app_commands.command(description="Münzen an jemanden schicken")
    async def geben(self, i: discord.Interaction, user: discord.Member, betrag: app_commands.Range[int, 1]):
        if betrag < 1 or user.bot or user.id == i.user.id:
            return await ephemeral(i, "❌ Ungültiger Empfänger oder Betrag.")
        if core.loan(i.guild_id, i.user.id):  # verhindert, geliehenes Geld vor der Pfändung an Zweitkonten zu schieben
            return await ephemeral(i, "🦈 Mit offenem Kredit kannst du nichts verschenken – erst `/kredit tilgen`.")
        if not core.transfer(i.guild_id, i.user.id, user.id, betrag):
            return await ephemeral(i, "❌ Nicht genug Münzen.")
        await i.response.send_message(embed=emb("💸 Überweisung", f"{i.user.mention} ➜ {user.mention}\n{coins(betrag)}",
                                                GREEN, i.user))

    @app_commands.command(description="Top 10 des Servers")
    async def top(self, i: discord.Interaction):
        rows = con.execute("SELECT user_id, balance, title FROM users WHERE guild_id = ? AND balance > 0 "
                           "ORDER BY balance DESC LIMIT 10", (i.guild_id,)).fetchall()
        medals = ["🥇", "🥈", "🥉"]
        lines = [f"{medals[n] if n < 3 else f'`{n + 1:>2}.`'} <@{r['user_id']}> · {coins(r['balance'])}"
                 + (f" · *{r['title']}*" if r["title"] else "") for n, r in enumerate(rows)]
        e = emb(f"🏆 Top 10 · {i.guild.name}", "\n".join(lines) or "Noch hat niemand Münzen – starte mit `/daily`!")
        if i.guild.icon:
            e.set_thumbnail(url=i.guild.icon.url)
        await i.response.send_message(embed=e)

    @app_commands.command(description="Rollen und Titel, die man kaufen kann")
    async def shop(self, i: discord.Interaction):
        items = shop_items(i.guild)
        e = emb("🛒 Shop", "Kaufen mit `/kaufen` – die Auswahl wird automatisch vorgeschlagen.")
        for prefix, name, empty in (("t:", "🏷️ Titel", "—"), ("r:", "🎭 Rollen", "*Noch keine – Admins: `/shop-rolle`*")):
            lines = [f"{label.split(' ', 1)[1]} · {coins(price)}" for key, label, price in items if key.startswith(prefix)]
            e.add_field(name=name, value="\n".join(lines) or empty, inline=False)
        e.set_footer(text=f"Dein Kontostand: {core.user(i.guild_id, i.user.id)['balance']:,} Münzen".replace(",", "."))
        await i.response.send_message(embed=e)

    @app_commands.command(description="Etwas aus dem Shop kaufen")
    async def kaufen(self, i: discord.Interaction, artikel: str):
        item = next((it for it in shop_items(i.guild) if it[0] == artikel), None)
        if not item:
            return await ephemeral(i, "❌ Unbekannter Artikel – siehe `/shop`.")
        key, label, price = item
        g, u = i.guild_id, i.user.id
        if key.startswith("t:"):
            if core.user(g, u)["title"] == key[2:]:
                return await ephemeral(i, "ℹ️ Diesen Titel trägst du schon.", GOLD)
            if not core.debit(g, u, price):
                return await ephemeral(i, f"❌ Nicht genug Münzen – du brauchst {coins(price)}.")
            with con:
                con.execute("UPDATE users SET title = ? WHERE guild_id = ? AND user_id = ?", (key[2:], g, u))
        else:
            role = i.guild.get_role(int(key[2:]))
            if role in i.user.roles:
                return await ephemeral(i, "ℹ️ Diese Rolle hast du schon.", GOLD)
            if not core.debit(g, u, price):
                return await ephemeral(i, f"❌ Nicht genug Münzen – du brauchst {coins(price)}.")
            try:
                await i.user.add_roles(role, reason="Shop-Kauf")
            except discord.HTTPException:
                core.credit(g, u, price)
                return await ephemeral(i, "❌ Ich darf diese Rolle nicht vergeben (Rechte/Rollen-Reihenfolge prüfen). "
                                          "Münzen erstattet.")
        await i.response.send_message(embed=emb("🛍️ Gekauft", f"{label} für {coins(price)}", GREEN, i.user))

    @kaufen.autocomplete("artikel")
    async def _artikel(self, i: discord.Interaction, current: str):
        return [app_commands.Choice(name=f"{label} – {price} Münzen", value=key)
                for key, label, price in shop_items(i.guild) if current.lower() in label.lower()][:25]

    @app_commands.command(name="shop-rolle", description="(Admin) Rolle in den Shop stellen – Preis 0 entfernt sie")
    @app_commands.default_permissions(manage_roles=True)
    async def shop_rolle(self, i: discord.Interaction, rolle: discord.Role, preis: app_commands.Range[int, 0]):
        if not i.user.guild_permissions.manage_roles:
            return await ephemeral(i, "🚫 Dafür brauchst du „Rollen verwalten“.")
        with con:
            if preis > 0:
                con.execute("INSERT OR REPLACE INTO shop_roles VALUES (?, ?, ?)", (i.guild_id, rolle.id, preis))
            else:
                con.execute("DELETE FROM shop_roles WHERE guild_id = ? AND role_id = ?", (i.guild_id, rolle.id))
        await ephemeral(i, f"✅ {rolle.mention} " + (f"kostet jetzt {coins(preis)}." if preis else "aus dem Shop entfernt."),
                        GREEN)


async def setup(bot: commands.Bot):
    await bot.add_cog(Economy())
