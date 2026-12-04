import os

import discord
from discord import app_commands
from discord.ext import commands

import core  # noqa: F401  lädt .env und legt die Datenbank an


class Bot(commands.Bot):
    async def setup_hook(self) -> None:
        for ext in ("cogs.economy", "cogs.casino", "cogs.tables", "cogs.kredit", "cogs.hilfe"):
            await self.load_extension(ext)
        self.command_ids = {c.name: c.id for c in await self.tree.sync()}  # für anklickbare Befehle in /hilfe


bot = Bot(
    command_prefix=commands.when_mentioned,
    intents=discord.Intents.default(),
    allowed_contexts=app_commands.AppCommandContext(guild=True),  # Economy ist pro Server, keine DMs
)

if __name__ == "__main__":
    bot.run(os.environ["DISCORD_TOKEN"])
