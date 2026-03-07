import os
import asyncio
from pathlib import Path

import discord
from discord.ext import commands, voice_recv
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN missing in .env")

discord.opus._load_default()

RECORDINGS_DIR = Path("recordings")
RECORDINGS_DIR.mkdir(exist_ok=True)

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


class TimedWaveSink(voice_recv.WaveSink):
    def __init__(self, filename: str):
        super().__init__(filename)


async def ensure_voice(ctx: commands.Context) -> voice_recv.VoiceRecvClient:
    if not ctx.author.voice or not ctx.author.voice.channel:
        raise RuntimeError("Join a voice channel first.")

    channel = ctx.author.voice.channel
    vc = ctx.voice_client

    if vc and vc.is_connected():
        if vc.channel != channel:
            await vc.move_to(channel)
        return vc  # type: ignore

    vc = await channel.connect(cls=voice_recv.VoiceRecvClient)
    return vc  # type: ignore


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")
    print("Recorder bot ready.")


@bot.command()
async def join(ctx: commands.Context):
    try:
        vc = await ensure_voice(ctx)
        await ctx.send(f"Joined **{vc.channel.name}**")
    except Exception as e:
        await ctx.send(f"Join failed: `{e}`")


@bot.command()
async def rec3(ctx: commands.Context):
    """
    Record ~3 seconds from the current VC into recordings/test.wav
    """
    try:
        vc = await ensure_voice(ctx)

        if vc.is_listening():
            await ctx.send("Already listening.")
            return

        out_path = RECORDINGS_DIR / "test.wav"
        if out_path.exists():
            out_path.unlink()

        sink = TimedWaveSink(str(out_path))
        finished = asyncio.Event()

        def after_listen(error: Exception | None):
            if error:
                print(f"Listen error: {error}")
            bot.loop.call_soon_threadsafe(finished.set)

        vc.listen(sink, after=after_listen)
        await ctx.send("Recording for 3 seconds... talk now.")

        await asyncio.sleep(3)

        vc.stop_listening()
        await finished.wait()

        await ctx.send(f"Saved recording to `{out_path}`")

    except Exception as e:
        await ctx.send(f"Recording failed: `{e}`")


@bot.command()
async def leave(ctx: commands.Context):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("Disconnected.")
    else:
        await ctx.send("Not connected.")


bot.run(TOKEN)
