import os
import discord
import asyncio
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv
import edge_tts
from openai import OpenAI

load_dotenv()

GUILD_ID = 931364426966245483

TOKEN = os.getenv("DISCORD_TOKEN")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=OPENAI_KEY)


intents = discord.Intents.default()
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)


VOICE = "en-US-GuyNeural"


async def generate_roast(name):
    def call():
        r = client.responses.create(
            model="gpt-4.1-mini",
            input=f"Write a short funny and demeaning roast for {name}. be as bluntly mean as possible and under 20 words."
        )
        return r.output_text.strip()

    return await asyncio.to_thread(call)


async def speak(vc, text):
    filename = "roast.mp3"

    tts = edge_tts.Communicate(text, VOICE)
    await tts.save(filename)

    vc.play(discord.FFmpegPCMAudio(filename))

    while vc.is_playing():
        await asyncio.sleep(0.1)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

    guild = discord.Object(id=GUILD_ID)

    # This makes commands show up fast in that one server
    bot.tree.copy_global_to(guild=guild)
    synced = await bot.tree.sync(guild=guild)

    print(f"Guild-synced {len(synced)} commands to {GUILD_ID}")




@bot.tree.command(name="join", description="Join your current voice channel")
async def join(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    if interaction.guild is None:
        await interaction.followup.send("Run this in a server, not DMs.", ephemeral=True)
        return

    member = interaction.user
    if not isinstance(member, discord.Member):
        await interaction.followup.send("Couldn't read your member context.", ephemeral=True)
        return

    # This uses cached voice state; no REST calls.
    if not member.voice or not member.voice.channel:
        await interaction.followup.send("Join a voice channel first.", ephemeral=True)
        return

    channel = member.voice.channel

    try:
        vc = interaction.guild.voice_client
        if vc and vc.is_connected():
            await vc.move_to(channel)
        else:
            await channel.connect()

        await interaction.followup.send(f"Joined **{channel.name}**.", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"Couldn't join: {e}", ephemeral=True)



@bot.tree.command(name="roast", description="Roast the user with AI")
async def roast(interaction: discord.Interaction):
    # ACK immediately so Discord doesn't expire the interaction
    await interaction.response.defer()

    vc = interaction.guild.voice_client if interaction.guild else None
    if not vc:
        await interaction.followup.send("I'm not in a voice channel.")
        return

    name = interaction.user.display_name

    roast_text = await generate_roast(name)

    # Send the text response via followup (since we deferred)
    await interaction.followup.send(roast_text)

    # Then speak it (this can take longer; no interaction timeout now)
    await speak(vc, roast_text)


@bot.tree.command(name="voicecheck", description="Debug audio channels")
async def voicecheck(interaction: discord.Interaction):

    guild = interaction.guild
    await interaction.response.defer(ephemeral=True)

    if guild is None:
        await interaction.followup.send("guild=None", ephemeral=True)
        return

    channels = await guild.fetch_channels()

    audio = [
        f"{c.name} ({type(c).__name__})"
        for c in channels
        if isinstance(c, (discord.VoiceChannel, discord.StageChannel))
    ]

    await interaction.followup.send(
        f"guild_id={guild.id}\nvisible_audio_channels={audio if audio else 'NONE'}",
        ephemeral=True
    )


bot.run(TOKEN)
