import discord
from discord.ext import commands
import json, os, time
from datetime import datetime

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Sauvegarde
if os.path.exists("data.json"):
    with open("data.json") as f: data = json.load(f)
else:
    data = {"invites": {}, "clans": {}, "voice_time": {}, "voice_join": {}}

def save():
    with open("data.json","w") as f: json.dump(data,f)

@bot.event
async def on_ready():
    print(f"Bot online: {bot.user}")

# 1 - ZID INVITE - ADMIN KAYZID LLI JAB NAS
@bot.command()
@commands.has_permissions(administrator=True)
async def addinvite(ctx, member: discord.Member):
    uid = str(member.id)
    data["invites"][uid] = data["invites"].get(uid, 0) + 1
    save()
    await ctx.send(f"✅ {member.mention} daba 3ndo **{data['invites'][uid]}/10** invites")

@bot.command()
async def invites(ctx, member: discord.Member = None):
    m = member or ctx.author
    n = data["invites"].get(str(m.id), 0)
    await ctx.send(f"📊 {m.mention} jab **{n}/10**")

# 2 - CREATE CLAN - KHAS YKON 3NDO 10
@bot.command()
async def createclan(ctx, tag: str, *, clan_name: str):
    uid = str(ctx.author.id)
    n = data["invites"].get(uid, 0)
    if n < 10:
        await ctx.send(f"❌ Mazal khassk **{10-n}** dnass bach tsawb clan. Daba 3ndk {n}/10")
        return
    if uid in data["clans"]:
        await ctx.send("❌ 3ndk clan deja!")
        return

    guild = ctx.guild
    # Role
    role = await guild.create_role(name=f"{tag} | {clan_name}", color=discord.Color.red())
    # Category
    overwrites = {guild.default_role: discord.PermissionOverwrite(view_channel=False), role: discord.PermissionOverwrite(view_channel=True, connect=True)}
    category = await guild.create_category(f"🧛 {tag} | {clan_name}", overwrites=overwrites)
    # Voice One Tap
    voice = await guild.create_voice_channel(f"🎤・One Tap - {tag}", category=category)
    text = await guild.create_text_channel(f"💬・{tag}-chat", category=category)
