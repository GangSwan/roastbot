import os
import uuid
import asyncio
from pathlib import Path

import disnake
from disnake.ext import commands
from dotenv import load_dotenv
import edge_tts

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

TEMP_DIR = Path("tts_cache")
TEMP_DIR.mkdir(exist_ok=True)

intents = disnake.Intents.default()
intents.voice_states = True
intents.guilds = True

bot = commands.InteractionBot(intents=intents)


async def ensure_voice(inter):
    if not inter.author.voice:
        raise RuntimeError("Join a voice channel first.")

    channel = inter.author.voice.channel

    vc = inter.guild.voice_client
    if vc and vc.is_connected():
        if vc.channel != channel:
            await vc.move_to(channel)
        return vc

    vc = await channel.connect()
    return vc


async def make_tts(text):
    filename = TEMP_DIR / f"{uuid.uuid4().hex}.mp3"
    communicator = edge_tts.Communicate(text=text, voice="en-US-GuyNeural")
    await communicator.save(str(filename))
    return filename


@bot.event
async def on_ready():
    print("Bot ready")
    print(bot.user)


@bot.slash_command(description="Join voice channel")
async def join(inter):
    await inter.response.defer(ephemeral=True)

    try:
        vc = await ensure_voice(inter)
        await inter.edit_original_response(
            f"Joined {vc.channel.name}"
        )
    except Exception as e:
        await inter.edit_original_response(str(e))


@bot.slash_command(description="Speak text")
async def say(inter, text: str):
    await inter.response.defer()

    vc = await ensure_voice(inter)

    audio_file = await make_tts(text)

    finished = asyncio.Event()

    def after_playing(error):
        finished.set()

    vc.play(
        disnake.FFmpegPCMAudio(str(audio_file)),
        after=after_playing
    )

    await finished.wait()

    os.remove(audio_file)

    await inter.edit_original_response(f"Said: {text}")


@bot.slash_command(description="Leave voice")
async def leave(inter):
    vc = inter.guild.voice_client

    if vc:
        await vc.disconnect()
        await inter.response.send_message("Disconnected")
    else:
        await inter.response.send_message("Not connected")


bot.run(TOKEN)
