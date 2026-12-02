import discord
from discord.ext import commands
import json
import os
import time
import asyncio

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
voice_start = {}

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    for guild in bot.guilds:
        for member in guild.members:
            if str(member.id) not in data["invites"]:
                data["invites"][str(member.id)] = 0
            # إلا كان شي واحد ديجا فالفوكال ملي شعل البوت، بدا نحسب ليه من دابا
            if member.voice and member.voice.channel:
                voice_start[str(member.id)] = time.time()
    save_data()
    bot.loop.create_task(save_voice_loop())

async def save_voice_loop():
    # كل دقيقة كيسيفط الساعات، باش إلا طفا البوت ما يضيع والو
    while True:
        await asyncio.sleep(60)
        now = time.time()
        for uid, start in list(voice_start.items()):
            data["voice"][uid] = data["voice"].get(uid, 0) + (now - start)
            voice_start[uid] = now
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
    # دخل للفوكال
    if after.channel and not before.channel:
        voice_start[str(member.id)] = time.time()
    # خرج من الفوكال
    if before.channel and not after.channel:
        start = voice_start.pop(str(member.id), None)
        if start:
            data["voice"][str(member.id)] = data["voice"].get(str(member.id), 0) + (time.time() - start)
            save_data()
    # بدل الروم
    if before.channel and after.channel and before.channel != after.channel:
        start = voice_start.pop(str(member.id), None)
        if start:
            data["voice"][str(member.id)] = data["voice"].get(str(member.id), 0) + (time.time() - start)
            save_data()
        voice_start[str(member.id)] = time.time()

def is_admin(ctx):
    return ctx.author.guild_permissions.administrator

def has_clan(user_id):
    for name, clan in data["clans"].items():
        if str(user_id) in clan["members"]:
            return name
    return None

def clean_nick(member):
    name = member.display_name
    if " | " in name:
        name = name.split(" | ", 1)[1]
    return name

async def set_tag(member, tag):
    try:
        await member.edit(nick=f"{tag} | {clean_nick(member)}")
        return True
    except:
        return False

def get_member_hours(uid):
    # الساعات المسجلة + الساعات اللي باقي دابا فالفوكال
    total = data["voice"].get(str(uid), 0)
    if str(uid) in voice_start:
        total += time.time() - voice_start[str(uid)]
    return total

def get_clan_hours(clan):
    total = 0
    for mid in clan["members"]:
        total += get_member_hours(mid)
    return total

@bot.command()
async def create_clan(ctx, name: str, tag: str):
    if has_clan(ctx.author.id):
        await ctx.send("عندك كلان ديجا!")
        return
    name = name.upper()
    tag = tag.upper()
    if name in data["clans"]:
        await ctx.send("هاد الكلان كاين ديجا!")
        return

    category = discord.utils.get(ctx.guild.categories, id=CLAN_CATEGORY_ID)
    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
        ctx.author: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True, speak=True),
        ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True)
    }
    # السمية هي سميت الكلان بالضبط
    text_ch = await ctx.guild.create_text_channel(f"{name}", category=category, overwrites=overwrites)
    voice_ch = await ctx.guild.create_voice_channel(f"{name}", category=category, overwrites=overwrites)

    data["clans"][name] = {"leader": str(ctx.author.id), "members": [str(ctx.author.id)], "tag": tag, "text_id": text_ch.id, "voice_id": voice_ch.id}
    save_data()
    await set_tag(ctx.author, tag)
    await ctx.send(f"تم انشاء كلان {name} بـ TAG {tag} ✅\nصايبت ليك {text_ch.mention} و {voice_ch.mention} خاصين غير بيكم")

@bot.command()
async def delete_clan(ctx, name: str):
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    if data["clans"][name]["leader"] != str(ctx.author.id) and not is_admin(ctx):
        await ctx.send("ماعندكش الحق!")
        return
    for ch_id in [data["clans"][name].get("text_id"), data["clans"][name].get("voice_id")]:
        if ch_id:
            ch = ctx.guild.get_channel(ch_id)
            if ch:
                try:
                    await ch.delete()
                except:
                    pass
    for member_id in data["clans"][name]["members"]:
        member = ctx.guild.get_member(int(member_id))
        if member:
            try:
                await member.edit(nick=clean_nick(member))
            except:
                pass
    del data["clans"][name]
    save_data()
    await ctx.send(f"تم حذف كلان {name}")

@bot.command()
async def add_member(ctx, member: discord.Member, name: str):
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    if str(member.id) in data["clans"][name]["members"]:
        await ctx.send("هاد العضو كاين ديجا فهاد الكلان")
        return
    data["clans"][name]["members"].append(str(member.id))
    save_data()
    tag = data["clans"][name].get("tag", name)
    for ch_id in [data["clans"][name].get("text_id"), data["clans"][name].get("voice_id")]:
        if ch_id:
            ch = ctx.guild.get_channel(ch_id)
            if ch:
                await ch.set_permissions(member, view_channel=True, send_messages=True, connect=True, speak=True)
    await set_tag(member, tag)
    await ctx.send(f"تم اضافة {member.mention} لكلان {name} و درت ليه TAG {tag} ✅")

@bot.command()
async def remove_member(ctx, member: discord.Member, name: str):
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    if str(member.id) not in data["clans"][name]["members"]:
        await ctx.send("هاد العضو ماكاينش فهاد الكلان")
        return
    data["clans"][name]["members"].remove(str(member.id))
    save_data()
    for ch_id in [data["clans"][name].get("text_id"), data["clans"][name].get("voice_id")]:
        if ch_id:
            ch = ctx.guild.get_channel(ch_id)
            if ch:
                await ch.set_permissions(member, overwrite=None)
    try:
        await member.edit(nick=clean_nick(member))
    except:
        pass
    await ctx.send(f"تم حذف {member.mention} من كلان {name} و حيدت ليه TAG ✅")

@bot.command()
async def clan_info(ctx, name: str):
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    clan = data["clans"][name]
    tag = clan.get("tag", name)
    hours = get_clan_hours(clan) / 3600
    await ctx.send(f"كلان {name} - TAG: {tag} - القائد: <@{clan['leader']}> - الاعضاء: {len(clan['members'])} - الساعات: {hours:.1f}h")

@bot.command()
async def top_clans(ctx):
    sorted_clans = sorted(data["clans"].items(), key=lambda x: get_clan_hours(x[1]), reverse=True)
    msg = "**Top Clans - على حساب الساعات:**\n"
    for i, (name, clan) in enumerate(sorted_clans[:10], 1):
        hours = get_clan_hours(clan) / 3600
        msg += f"{i}. {name} [{clan.get('tag', name)}] - {hours:.1f} ساعة - {len(clan['members'])} عضو\n"
    await ctx.send(msg)

@bot.command()
async def top_invites(ctx):
    sorted_inv = sorted(data["invites"].items(), key=lambda x: x[1], reverse=True)
    msg = "**Top Invites:**\n"
    for i, (uid, count) in enumerate(sorted_inv[:10], 1):
        msg += f"{i}. <@{uid}> - {count} دعوة\n"
    await ctx.send(msg)

bot.run(TOKEN)
