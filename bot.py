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
COLEADER_ROLE_NAME = "🛡️ • Co-Leader"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            d = json.load(f)
            if "pending_invites" not in d:
                d["pending_invites"] = {}
            return d
    return {"clans": {}, "invites": {}, "voice": {}, "pending_invites": {}}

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
            if member.voice and member.voice.channel:
                voice_start[str(member.id)] = time.time()
    save_data()
    bot.loop.create_task(save_voice_loop())

async def save_voice_loop():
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
    if after.channel and not before.channel:
        voice_start[str(member.id)] = time.time()
    if before.channel and not after.channel:
        start = voice_start.pop(str(member.id), None)
        if start:
            data["voice"][str(member.id)] = data["voice"].get(str(member.id), 0) + (time.time() - start)
            save_data()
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
    total = data["voice"].get(str(uid), 0)
    if str(uid) in voice_start:
        total += time.time() - voice_start[str(uid)]
    return total

def get_clan_hours(clan):
    total = 0
    for mid in clan["members"]:
        total += get_member_hours(mid)
    return total

def can_manage_clan(ctx, clan):
    if is_admin(ctx):
        return True
    if clan["leader"] == str(ctx.author.id):
        return True
    if str(ctx.author.id) in clan.get("co_leaders", []):
        return True
    return False

@bot.command()
async def create_clan(ctx, name: str, tag: str):
    allowed_role = discord.utils.get(ctx.guild.roles, name="🛠️・Clan Leader")
    if allowed_role not in ctx.author.roles and not is_admin(ctx):
        await ctx.send("❌ ماعندكش رول 🛠️・Clan Leader باش تصاوب كلان!")
        return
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
    text_ch = await ctx.guild.create_text_channel(f"{name}", category=category, overwrites=overwrites)
    voice_ch = await ctx.guild.create_voice_channel(f"{name}", category=category, overwrites=overwrites)

    data["clans"][name] = {"leader": str(ctx.author.id), "co_leaders": [], "members": [str(ctx.author.id)], "tag": tag, "text_id": text_ch.id, "voice_id": voice_ch.id}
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
    clan = data["clans"][name]
    co_role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
    if co_role:
        for co_id in clan.get("co_leaders", []):
            m = ctx.guild.get_member(int(co_id))
            if m:
                try:
                    await m.remove_roles(co_role)
                except:
                    pass
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
        if ch_id:
            ch = ctx.guild.get_channel(ch_id)
            if ch:
                try:
                    await ch.delete()
                except:
                    pass
    for member_id in clan["members"]:
        member = ctx.guild.get_member(int(member_id))
        if member:
            try:
                await member.edit(nick=clean_nick(member))
            except:
                pass
    # حيد الدعوات ديال هاد الكلان
    for uid in list(data.get("pending_invites", {}).keys()):
        if data["pending_invites"][uid].get("clan") == name:
            del data["pending_invites"][uid]
    del data["clans"][name]
    save_data()
    await ctx.send(f"تم حذف كلان {name}")

@bot.command()
async def add_coleader(ctx, member: discord.Member):
    clan_name = has_clan(ctx.author.id)
    if not clan_name:
        await ctx.send("❌ ماعندكش كلان!")
        return
    clan = data["clans"][clan_name]
    if clan["leader"] != str(ctx.author.id):
        await ctx.send("❌ غير القائد اللي يقدر يزيد مساعد!")
        return
    if str(member.id) not in clan["members"]:
        await ctx.send("❌ هاد العضو ماشي فالكلان ديالك! زيدو بعدا بـ !add_member")
        return
    if str(member.id) == clan["leader"]:
        await ctx.send("❌ هذا هو القائد ديجا!")
        return
    co = clan.get("co_leaders", [])
    if str(member.id) in co:
        await ctx.send("هاد العضو مساعد ديجا!")
        return
    if len(co) >= 5:
        await ctx.send("❌ وصلتي لـ 5 ديال المساعدين، ماكس!")
        return
    co.append(str(member.id))
    clan["co_leaders"] = co
    save_data()
    role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
    if role:
        try:
            await member.add_roles(role)
        except:
            pass
    await ctx.send(f"✅ {member.mention} ولا دابا مساعد فكلان **{clan_name}** + خد رول 🛡️ • Co-Leader")

@bot.command()
async def remove_coleader(ctx, member: discord.Member):
    clan_name = has_clan(ctx.author.id)
    if not clan_name:
        await ctx.send("❌ ماعندكش كلان!")
        return
    clan = data["clans"][clan_name]
    if clan["leader"] != str(ctx.author.id):
        await ctx.send("❌ غير القائد!")
        return
    co = clan.get("co_leaders", [])
    if str(member.id) in co:
        co.remove(str(member.id))
        clan["co_leaders"] = co
        save_data()
        role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
        if role:
            try:
                await member.remove_roles(role)
            except:
                pass
        await ctx.send(f"✅ تحيد {member.mention} من المساعدين و تحيد ليه الرول")
    else:
        await ctx.send("هاد العضو ماشي مساعد!")

@bot.command()
async def add_member(ctx, member: discord.Member, name: str):
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    clan = data["clans"][name]
    if not can_manage_clan(ctx, clan):
        await ctx.send("❌ غير القائد و المساعدين اللي يقدرو يدخلو الدراري!")
        return
    if str(member.id) in clan["members"]:
        await ctx.send("هاد العضو كاين ديجا فهاد الكلان")
        return
    if has_clan(member.id):
        await ctx.send("❌ هاد العضو عندو كلان آخر ديجا!")
        return
    # خاصو يكون فالفوكال عاد تصيفط الدعوة
    if not member.voice or not member.voice.channel:
        await ctx.send(f"❌ {member.mention} ماداخلش تا فوكال دابا!\nخاصو يدخل لشي فوكال عاد نقدر نصيفط ليه الدعوة ديال كلان **{name}**")
        return
    if "pending_invites" not in data:
        data["pending_invites"] = {}
    data["pending_invites"][str(member.id)] = {"clan": name, "by": str(ctx.author.id)}
    save_data()
    await ctx.send(f"📩 صيفطنا دعوة لـ {member.mention} لكلان **{name}**\nحيت هو فالفوكال دابا، خاصو يقبل بـ `!accept {name}` ولا يرفض بـ `!decline {name}`")

@bot.command()
async def accept(ctx, name: str):
    name = name.upper()
    pending = data.get("pending_invites", {}).get(str(ctx.author.id))
    if not pending or pending["clan"] != name:
        await ctx.send("❌ ماعندكش دعوة لهاد الكلان!")
        return
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    # خاصو يبقى فالفوكال باش يقبل
    if not ctx.author.voice or not ctx.author.voice.channel:
        await ctx.send(f"❌ خاصك تكون فالفوكال باش تقبل الدعوة!\nدخل لشي فوكال و عاود كتب `!accept {name}`")
        return
    clan = data["clans"][name]
    if has_clan(ctx.author.id):
        await ctx.send("❌ عندك كلان آخر ديجا!")
        del data["pending_invites"][str(ctx.author.id)]
        save_data()
        return
    clan["members"].append(str(ctx.author.id))
    del data["pending_invites"][str(ctx.author.id)]
    save_data()
    tag = clan.get("tag", name)
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
        if ch_id:
            ch = ctx.guild.get_channel(ch_id)
            if ch:
                await ch.set_permissions(ctx.author, view_channel=True, send_messages=True, connect=True, speak=True)
    await set_tag(ctx.author, tag)
    await ctx.send(f"✅ {ctx.author.mention} قبل الدعوة و دخل لكلان **{name}** و درنا ليه TAG {tag}")

@bot.command()
async def decline(ctx, name: str):
    name = name.upper()
    pending = data.get("pending_invites", {}).get(str(ctx.author.id))
    if not pending or pending["clan"] != name:
        await ctx.send("❌ ماعندكش دعوة لهاد الكلان!")
        return
    del data["pending_invites"][str(ctx.author.id)]
    save_data()
    await ctx.send(f"❌ {ctx.author.mention} رفض الدعوة ديال كلان **{name}**")

@bot.command()
async def remove_member(ctx, member: discord.Member, name: str):
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("ماكاينش هاد الكلان")
        return
    clan = data["clans"][name]
    if not can_manage_clan(ctx, clan):
        await ctx.send("❌ غير القائد و المساعدين اللي يقدرو يحيدو الدراري!")
        return
    if str(member.id) not in clan["members"]:
        await ctx.send("هاد العضو ماكاينش فهاد الكلان")
        return
    if str(member.id) == clan["leader"]:
        await ctx.send("❌ مايمكنش تحيد القائد!")
        return
    clan["members"].remove(str(member.id))
    if str(member.id) in clan.get("co_leaders", []):
        clan["co_leaders"].remove(str(member.id))
        role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
        if role:
            try:
                await member.remove_roles(role)
            except:
                pass
    save_data()
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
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
    co_list = clan.get("co_leaders", [])
    co_text = ", ".join([f"<@{uid}>" for uid in co_list]) if co_list else "ماكاينش"
    await ctx.send(f"كلان {name} - TAG: {tag}\nالقائد: <@{clan['leader']}>\nالمساعدين ({len(co_list)}/5): {co_text}\nالاعضاء: {len(clan['members'])} - الساعات: {hours:.1f}h")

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
