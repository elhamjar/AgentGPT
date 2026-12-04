"""/hilfe: Übersicht aller Befehle, automatisch aus den Cogs erzeugt – bleibt so immer aktuell."""
import discord
from discord import app_commands
from discord.ext import commands

from core import BLUE, MAX_BET, emb


def commands_of(cog: commands.Cog) -> list[app_commands.Command]:
    return [c for c in cog.walk_app_commands() if isinstance(c, app_commands.Command)]  # inkl. Unterbefehle (/kredit …)


def mention(bot: commands.Bot, cmd: app_commands.Command) -> str:
    """Anklickbarer Befehl (</name:id>), falls die ID vom Sync bekannt ist."""
    cid = getattr(bot, "command_ids", {}).get((cmd.root_parent or cmd).name)
    return f"</{cmd.qualified_name}:{cid}>" if cid else f"`/{cmd.qualified_name}`"


def page(bot: commands.Bot, category: str | None) -> discord.Embed:
    cogs = {n: c for n, c in bot.cogs.items() if commands_of(c) and n != Hilfe.__cog_name__}
    if category not in cogs:
        e = emb("📖 Hilfe", "Wähle unten eine Kategorie.\nNeu hier? Starte mit **/daily** und **/arbeiten**.", BLUE)
        for name, cog in cogs.items():
            e.add_field(name=name, value=f"{cog.description}\n*{len(commands_of(cog))} Befehle*")
        e.set_footer(text=f"Max. Einsatz pro Spiel: {MAX_BET:,} Münzen · nur virtuelle Münzen".replace(",", "."))
        return e
    lines = []
    for cmd in commands_of(cogs[category]):
        params = " ".join(f"`{p.name}`" if p.required else f"`[{p.name}]`" for p in cmd.parameters)
        lines.append(f"{mention(bot, cmd)} {params}\n╰ {cmd.description}")
    return emb(f"📖 {category}", "\n".join(lines), BLUE).set_footer(text="[ ] = optional")


class HelpView(discord.ui.View):
    def __init__(self, bot: commands.Bot):
        super().__init__(timeout=300)
        self.bot = bot
        self.pick.options = [discord.SelectOption(label="Übersicht", emoji="📖", value="")] + [
            discord.SelectOption(label=name, value=name, description=cog.description[:100])
            for name, cog in bot.cogs.items() if commands_of(cog) and name != Hilfe.__cog_name__]

    @discord.ui.select(placeholder="Kategorie wählen …")
    async def pick(self, i: discord.Interaction, select: discord.ui.Select):
        await i.response.edit_message(embed=page(self.bot, select.values[0]), view=self)


class Hilfe(commands.Cog, name="📖 Hilfe"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(description="Alle Befehle im Überblick")
    async def hilfe(self, i: discord.Interaction):
        await i.response.send_message(embed=page(self.bot, None), view=HelpView(self.bot), ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Hilfe(bot))
