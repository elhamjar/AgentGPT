"""Kredithai: schnelles Geld, teure Zinsen, Pfändung bei Verzug (Logik der Pfändung: core.collect)."""
import time

import discord
from discord import app_commands
from discord.ext import commands

import core
from core import GOLD, GREEN, GREY, RED, coins, con, emb, ephemeral

MAX_LOAN, LOAN_RATE, LOAN_DAYS = 5_000, 1.3, 3  # 30 % Zinsen sofort, 3 Tage Laufzeit
SHARK = "Vinnie „der Hai“"


class Contract(discord.ui.View):
    """Vertrag zum Unterschreiben – nur der Nutzer sieht ihn (ephemeral), daher kein Besitzer-Check nötig."""

    def __init__(self, amount: int):
        super().__init__(timeout=60)
        self.amount, self.debt = amount, round(amount * LOAN_RATE)

    @discord.ui.button(label="Unterschreiben", emoji="✍️", style=discord.ButtonStyle.danger)
    async def sign(self, i: discord.Interaction, _):
        self.stop()
        if core.loan(i.guild_id, i.user.id):  # erneut prüfen: zwei offene Verträge dürfen nicht beide durchgehen
            return await i.response.edit_message(embed=emb(None, "❌ Du hast schon einen offenen Kredit.", RED), view=None)
        due = int(time.time()) + LOAN_DAYS * 86400
        with con:
            con.execute("INSERT INTO loans (guild_id, user_id, debt, due) VALUES (?, ?, ?, ?)",
                        (i.guild_id, i.user.id, self.debt, due))
        core.credit(i.guild_id, i.user.id, self.amount)
        e = emb("🦈 Deal.", f"*„Pünktlich zahlen, dann bleiben wir Freunde.“*\n\n+{coins(self.amount)} auf dein Konto", GREEN, i.user)
        e.add_field(name="Du schuldest", value=coins(self.debt))
        e.add_field(name="Fällig", value=f"<t:{due}:R>")
        await i.response.edit_message(embed=e, view=None)

    @discord.ui.button(label="Lieber nicht", style=discord.ButtonStyle.secondary)
    async def cancel(self, i: discord.Interaction, _):
        self.stop()
        await i.response.edit_message(embed=emb(None, "🦈 *„Du weißt, wo du mich findest.“*", GREY), view=None)


class Kredit(commands.GroupCog, name="🦈 Kredithai", group_name="kredit", group_description="Geld leihen beim Kredithai"):
    """Schnelles Geld – mit Zinsen, die wehtun."""

    @app_commands.command(description=f"Bis zu {MAX_LOAN} Münzen leihen (30 % Zinsen, {LOAN_DAYS} Tage)")
    async def aufnehmen(self, i: discord.Interaction, betrag: app_commands.Range[int, 100, MAX_LOAN]):
        if core.loan(i.guild_id, i.user.id):
            return await ephemeral(i, "🦈 *„Erst zahlst du zurück, was du mir schuldest.“* – `/kredit status`")
        v = Contract(betrag)
        e = emb(f"📜 Vertrag mit {SHARK}", "*„Ich helf dir aus. Aber vergiss nicht, wem du was schuldest.“*", GOLD, i.user)
        e.add_field(name="Du bekommst", value=coins(betrag))
        e.add_field(name="Du zahlst zurück", value=coins(v.debt))
        e.add_field(name="Frist", value=f"{LOAN_DAYS} Tage")
        e.add_field(name="⚠️ Bei Verzug", value=f"+{round((core.LOAN_PENALTY - 1) * 100)} % Strafzins und **Pfändung**: "
                                                "jede Münze auf deinem Konto geht an den Hai, bis alles bezahlt ist.",
                    inline=False)
        await i.response.send_message(embed=e, view=v, ephemeral=True)

    @app_commands.command(description="Schulden zurückzahlen (ohne Betrag: alles)")
    async def tilgen(self, i: discord.Interaction, betrag: app_commands.Range[int, 1] | None = None):
        g, u = i.guild_id, i.user.id
        loan = core.loan(g, u)
        if not loan:
            return await ephemeral(i, "✅ Du hast keine Schulden.", GREEN)
        pay = min(betrag or loan["debt"], loan["debt"])
        if pay < 1 or not core.debit(g, u, pay):
            return await ephemeral(i, f"❌ Nicht genug Münzen – du willst {coins(pay)} zahlen, "
                                      f"hast aber {coins(core.user(g, u)['balance'])}.")
        rest = loan["debt"] - pay
        with con:
            if rest:
                con.execute("UPDATE loans SET debt = ? WHERE guild_id = ? AND user_id = ?", (rest, g, u))
            else:
                con.execute("DELETE FROM loans WHERE guild_id = ? AND user_id = ?", (g, u))
        text = (f"Gezahlt: {coins(pay)}\nNoch offen: {coins(rest)}" if rest
                else f"Gezahlt: {coins(pay)}\n🤝 *„Schön, mit dir Geschäfte zu machen.“*")
        await i.response.send_message(embed=emb("🦈 Rückzahlung", text, GREEN if not rest else GOLD, i.user), ephemeral=True)

    @app_commands.command(description="Offene Schulden und Frist anzeigen")
    async def status(self, i: discord.Interaction):
        loan = core.loan(i.guild_id, i.user.id)
        if not loan:
            return await ephemeral(i, f"✅ Keine Schulden. Der Hai leiht dir bis zu {coins(MAX_LOAN)} – `/kredit aufnehmen`.",
                                   GREEN)
        overdue = loan["penalized"]  # core.loan hat bei Fälligkeit schon gepfändet und markiert
        e = emb("🦈 Deine Schulden", f"# {loan['debt']:,} {core.COIN}".replace(",", "."), RED if overdue else GOLD, i.user)
        e.add_field(name="Status", value="🚨 **Überfällig – Pfändung läuft**" if overdue else f"Fällig <t:{loan['due']}:R>")
        e.add_field(name="Zurückzahlen", value="`/kredit tilgen`")
        await i.response.send_message(embed=e, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Kredit())
