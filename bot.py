import discord
from discord.ext import commands
import json
import os

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

TOKEN = os.getenv("DISCORD_TOKEN")
CLAN_CATEGORY_ID = 1445908648023162997
LOGS_CHANNEL_ID = 1445908648023163002
DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {"clans": {}, "invites": {}, "voice": {}}

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

data = load_data()

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    for guild in bot.guilds:
        for member in guild.members:
            if str(member.id) not in data["invites"]:
                data["invites"][str(member.id)] = 0
    save_data()

@bot.event
async def on_member_join(member):
    data["invites"][str(member.id)] = 0
    save_data()

@bot.event
async def on_member_remove(member):
    data["invites"].pop(str(member.id), None)
    save_data()

@bot.event
async def on_voice_state_update(member, before, after):
    if after.channel:
        data["voice"][str(member.id)] = data["voice"].get(str(member.id), 0) + 1
        save_data()

def is_admin(ctx):
    return ctx.author.guild_permissions.administrator

def has_clan(user_id):
    for name, clan in data["clans"].items():
        if str(user_id) in clan["members"]:
            return name
    return None

@bot.command()
async def create_clan(ctx, name: str):
    if has_clan(ctx.author.id):
        await ctx.send("عندك كلان ديجا!")
        return
    if name in data["clans"]:
        await ctx.send("هاد الكلان كاين ديجا!")
        return
    data["clans"][name] = {"leader": str(ctx.author.id), "members": [str(ctx.author.id)]}
    save_data()
    await ctx.send(f"تم انشاء كلان {name} ✅")

@bot.command()
async def delete_clan(ctx, name: str):
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    if data["clans"][name]["leader"] != str(ctx.author.id) and not is_admin(ctx):
        await ctx.send("ماعندكش الحق!")
        return
    del data["clans"][name]
    save_data()
    await ctx.send(f"تم حذف كلان {name}")

@bot.command()
async def add_member(ctx, member: discord.Member, name: str):
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    data["clans"][name]["members"].append(str(member.id))
    save_data()
    await ctx.send(f"تم اضافة {member.mention} لكلان {name}")

@bot.command()
async def clan_info(ctx, name: str):
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    clan = data["clans"][name]
    await ctx.send(f"كلان {name} - القائد: <@{clan['leader']}> - الاعضاء: {len(clan['members'])}")

@bot.command()
async def top_clans(ctx):
    sorted_clans = sorted(data["clans"].items(), key=lambda x: len(x[1]["members"]), reverse=True)
    msg = "**Top Clans:**\n"
    for i, (name, clan) in enumerate(sorted_clans[:10], 1):
        msg += f"{i}. {name} - {len(clan['members'])} عضو\n"
    await ctx.send(msg)

@bot.command()
async def top_invites(ctx):
    sorted_inv = sorted(data["invites"].items(), key=lambda x: x[1], reverse=True)
    msg = "**Top Invites:**\n"
    for i, (uid, count) in enumerate(sorted_inv[:10], 1):
        msg += f"{i}. <@{uid}> - {count} دعوة\n"
    await ctx.send(msg)

bot.run(TOKEN)
