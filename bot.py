import discord
from discord.ext import commands
import json
import os
import time
import asyncio
import random

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix=["$", "&", "!"], intents=intents)

TOKEN = os.getenv("DISCORD_TOKEN")
CLAN_CATEGORY_ID = 1445908648023162997
LOGS_CHANNEL_ID = 1445908648023163002
DATA_FILE = "data.json"
COLEADER_ROLE_NAME = "🛡️ • Co-Leader"

# ===== FANCY TAG : MRC -> 𝙈𝙍𝘾 =====
FANCY_MAP = {
    'A': '𝘼', 'B': '𝘽', 'C': '𝘾', 'D': '𝘿', 'E': '𝙀', 'F': '𝙁', 'G': '𝙂', 'H': '𝙃', 'I': '𝙄', 'J': '𝙅',
    'K': '𝙆', 'L': '𝙇', 'M': '𝙈', 'N': '𝙉', 'O': '𝙊', 'P': '𝙋', 'Q': '𝙌', 'R': '𝙍', 'S': '𝙎', 'T': '𝙏',
    'U': '𝙐', 'V': '𝙑', 'W': '𝙒', 'X': '𝙓', 'Y': '𝙔', 'Z': '𝙕',
    'a': '𝙖', 'b': '𝙗', 'c': '𝙘', 'd': '𝙙', 'e': '𝙚', 'f': '𝙛', 'g': '𝙜', 'h': '𝙝', 'i': '𝙞', 'j': '𝙟',
    'k': '𝙠', 'l': '𝙡', 'm': '𝙢', 'n': '𝙣', 'o': '𝙤', 'p': '𝙥', 'q': '𝙦', 'r': '𝙧', 's': '𝙨', 't': '𝙩',
    'u': '𝙪', 'v': '𝙫', 'w': '𝙬', 'x': '𝙭', 'y': '𝙮', 'z': '𝙯',
    '0': '𝟬', '1': '𝟭', '2': '𝟮', '3': '𝟯', '4': '𝟰', '5': '𝟱', '6': '𝟲', '7': '𝟳', '8': '𝟴', '9': '𝟵'
}
def stylize(text):
    return ''.join(FANCY_MAP.get(c, c) for c in text)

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

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h}h {m}m {s}s"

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
    # قديم: MRC | Tyler
    if " | " in name:
        name = name.split(" | ", 1)[1]
        return name.strip()
    # جديد: 𝙈𝙍𝘾  Tyler  - جوج فراغات
    if "  " in name:
        first, rest = name.split("  ", 1)
        # إلا كان الأول قصير (تاغ) حيدو
        if len(first.strip()) <= 10 and rest.strip():
            return rest.strip()
    return name.strip()

async def set_tag(member, tag):
    try:
        await member.edit(nick=f"{stylize(tag)}  {clean_nick(member)}")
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

async def remove_from_clan(guild, member, clan_name):
    clan = data["clans"][clan_name]
    if str(member.id) in clan["members"]:
        clan["members"].remove(str(member.id))
    if str(member.id) in clan.get("co_leaders", []):
        clan["co_leaders"].remove(str(member.id))
        role = discord.utils.get(guild.roles, name=COLEADER_ROLE_NAME)
        if role:
            try:
                await member.remove_roles(role)
            except:
                pass
    if clan.get("role_id"):
        cro = guild.get_role(clan["role_id"])
        if cro:
            try:
                await member.remove_roles(cro)
            except:
                pass
    save_data()
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
        if ch_id:
            ch = guild.get_channel(ch_id)
            if ch:
                await ch.set_permissions(member, overwrite=None)
    try:
        await member.edit(nick=clean_nick(member))
    except:
        pass

# ================= INVITE VIEW =================
class InviteView(discord.ui.View):
    def __init__(self, member_id, clan_name):
        super().__init__(timeout=30)
        self.member_id = member_id
        self.clan_name = clan_name
        self.message = None

    async def on_timeout(self):
        if str(self.member_id) in data.get("pending_invites", {}):
            del data["pending_invites"][str(self.member_id)]
            save_data()
        if self.message:
            try:
                await self.message.edit(content="⏰ This invitation has expired (30s)", embed=None, view=None)
            except:
                pass

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.green)
    async def accept_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.member_id:
            await interaction.response.send_message("❌ This invite is not for you!", ephemeral=True)
            return
        if not interaction.user.voice or not interaction.user.voice.channel:
            await interaction.response.send_message("❌ You must be in a voice channel to accept!", ephemeral=True)
            return
        name = self.clan_name
        if name not in data["clans"]:
            await interaction.response.send_message("❌ This clan doesn't exist!", ephemeral=True)
            return
        clan = data["clans"][name]
        if has_clan(interaction.user.id):
            await interaction.response.send_message("❌ You already have another clan!", ephemeral=True)
            return
        clan["members"].append(str(interaction.user.id))
        data["pending_invites"].pop(str(interaction.user.id), None)
        save_data()
        tag = clan.get("tag", name)
        for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
            if ch_id:
                ch = interaction.guild.get_channel(ch_id)
                if ch:
                    await ch.set_permissions(interaction.user, view_channel=True, send_messages=True, connect=True, speak=True)
        if clan.get("role_id"):
            cro = interaction.guild.get_role(clan["role_id"])
            if cro:
                try:
                    await interaction.user.add_roles(cro)
                except:
                    pass
        await set_tag(interaction.user, tag)
        await interaction.response.send_message(f"✅ You joined clan **{name}** - TAG **{stylize(tag)}** added!", ephemeral=True)
        if self.message:
            try:
                await self.message.edit(content=f"✅ {interaction.user.mention} accepted the invite for **{name}**", embed=None, view=None)
            except:
                pass
        self.stop()

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.red)
    async def decline_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.member_id:
            await interaction.response.send_message("❌ This invite is not for you!", ephemeral=True)
            return
        data["pending_invites"].pop(str(interaction.user.id), None)
        save_data()
        await interaction.response.send_message(f"❌ You declined the invite for **{self.clan_name}**", ephemeral=True)
        if self.message:
            try:
                await self.message.edit(content=f"❌ {interaction.user.mention} declined the invite for **{self.clan_name}**", embed=None, view=None)
            except:
                pass
        self.stop()

# ================= CLAN CREATE / DELETE =================
@bot.command(aliases=["cc"])
async def create_clan(ctx, name: str, tag: str):
    allowed_role = discord.utils.get(ctx.guild.roles, name="🛠️・Clan Leader")
    if allowed_role not in ctx.author.roles and not is_admin(ctx):
        await ctx.send("❌ You don't have the 🛠️・Clan Leader role to create a clan!")
        return
    if has_clan(ctx.author.id):
        await ctx.send("❌ You already have a clan!")
        return
    name = name.upper()
    tag = tag.upper()
    if name in data["clans"]:
        await ctx.send("❌ This clan already exists!")
        return
    category = discord.utils.get(ctx.guild.categories, id=CLAN_CATEGORY_ID)
    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
        ctx.author: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True, speak=True),
        ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True)
    }
    clan_role = await ctx.guild.create_role(name=name)
    text_ch = await ctx.guild.create_text_channel(f"{name}", category=category, overwrites=overwrites)
    voice_ch = await ctx.guild.create_voice_channel(f"{name}", category=category, overwrites=overwrites)
    try:
        await ctx.author.add_roles(clan_role)
    except:
        pass
    clan_id = random.randint(10000, 99999)
    while any(c.get("clan_id") == clan_id for c in data["clans"].values()):
        clan_id = random.randint(10000, 99999)
    data["clans"][name] = {
        "leader": str(ctx.author.id), "co_leaders": [], "members": [str(ctx.author.id)],
        "tag": tag, "text_id": text_ch.id, "voice_id": voice_ch.id,
        "role_id": clan_role.id, "clan_id": clan_id, "created_at": time.time(), "pic": None
    }
    save_data()
    await set_tag(ctx.author, tag)
    await ctx.send(f"✅ Clan **{name}** created with TAG **{stylize(tag)}**\nCreated {text_ch.mention} and {voice_ch.mention} only for you")

@bot.command(aliases=["dc"])
async def delete_clan(ctx, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            await ctx.send("❌ You don't have a clan!")
            return
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("❌ This clan doesn't exist!")
        return
    if data["clans"][name]["leader"] != str(ctx.author.id) and not is_admin(ctx):
        await ctx.send("❌ You don't have permission!")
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
    if clan.get("role_id"):
        cro = ctx.guild.get_role(clan["role_id"])
        if cro:
            try:
                await cro.delete()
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
    for uid in list(data.get("pending_invites", {}).keys()):
        if data["pending_invites"][uid].get("clan") == name:
            del data["pending_invites"][uid]
    del data["clans"][name]
    save_data()
    await ctx.send(f"✅ Clan **{name}** has been deleted")

# ================= SET CLAN PIC =================
@bot.command(aliases=["setpic", "clanpic", "setclanpic", "clanphoto"])
async def set_clan_pic(ctx, url: str = None):
    name = has_clan(ctx.author.id)
    if not name:
        await ctx.send("❌ You don't have a clan!")
        return
    clan = data["clans"][name]
    if clan["leader"] != str(ctx.author.id) and not is_admin(ctx):
        await ctx.send("❌ Only the leader can change clan photo!")
        return
    pic_url = url
    if ctx.message.attachments:
        pic_url = ctx.message.attachments[0].url
    if not pic_url:
        await ctx.send("❌ صيفط تصويرة ولا لينك!\nمثال: `&setpic` + تصويرة\nولا `&setpic https://...`")
        return
    clan["pic"] = pic_url
    save_data()
    embed = discord.Embed(title=f"✅ Clan {name} photo updated!", color=0x2b2d31)
    embed.set_thumbnail(url=pic_url)
    await ctx.send(embed=embed)

# ================= FIX OLD CLANS =================
@bot.command(aliases=["fix"])
async def fix_clans(ctx):
    if not is_admin(ctx):
        await ctx.send("❌ Admin only!")
        return
    fixed = 0
    for name, clan in data["clans"].items():
        changed = False
        if "clan_id" not in clan:
            clan["clan_id"] = random.randint(10000, 99999)
            changed = True
        if "created_at" not in clan:
            clan["created_at"] = time.time()
            changed = True
        if "pic" not in clan:
            clan["pic"] = None
            changed = True
        if "role_id" not in clan:
            role = await ctx.guild.create_role(name=name)
            clan["role_id"] = role.id
            for mid in clan["members"]:
                m = ctx.guild.get_member(int(mid))
                if m:
                    try:
                        await m.add_roles(role)
                    except:
                        pass
            changed = True
        if changed:
            fixed += 1
    save_data()
    await ctx.send(f"✅ Fixed {fixed} clans! Now they have ID / Role / Created / Pic")

# ================= ADD / REMOVE MEMBER =================
@bot.command(aliases=["add", "adduser"])
async def add_member(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            await ctx.send("❌ You don't have a clan! Use `&adduser @user CLANNAME`")
            return
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("❌ This clan doesn't exist!")
        return
    clan = data["clans"][name]
    if not can_manage_clan(ctx, clan):
        await ctx.send("❌ Only the leader and co-leaders can add members!")
        return
    if str(member.id) in clan["members"]:
        await ctx.send("❌ This member is already in this clan")
        return
    if has_clan(member.id):
        await ctx.send("❌ This member already has another clan!")
        return
    if not member.voice or not member.voice.channel:
        await ctx.send(f"❌ {member.mention} is not in any voice channel right now!\nHe must join a voice channel first so we can send him the invite for clan **{name}**")
        return
    if "pending_invites" not in data:
        data["pending_invites"] = {}
    data["pending_invites"][str(member.id)] = {"clan": name, "by": str(ctx.author.id)}
    save_data()
    embed = discord.Embed(
        title="Clan Invitation",
        description=f"{member.mention}, you have been invited to join **{name}**!\n\nInvited by: {ctx.author.mention}\n\nThis invitation expires in 30 seconds",
        color=0x2b2d31
    )
    if clan.get("pic"):
        embed.set_thumbnail(url=clan["pic"])
    elif ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    embed.set_footer(text="This invitation expires in 30 seconds")
    view = InviteView(member.id, name)
    msg = await ctx.send(embed=embed, view=view)
    view.message = msg

@bot.command(aliases=["removeuser", "kick", "rm", "remove"])
async def remove_member(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            await ctx.send("❌ You don't have a clan!")
            return
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("❌ This clan doesn't exist!")
        return
    clan = data["clans"][name]
    if not can_manage_clan(ctx, clan):
        await ctx.send("❌ Only the leader and co-leaders can remove members!")
        return
    if str(member.id) not in clan["members"]:
        await ctx.send("❌ This member is not in this clan")
        return
    if str(member.id) == clan["leader"]:
        await ctx.send("❌ You can't remove the leader! He must use `$dc` to delete the clan.")
        return
    await remove_from_clan(ctx.guild, member, name)
    await ctx.send(f"✅ {member.mention} removed from clan **{name}** and TAG removed")

@bot.command(aliases=["leave"])
async def leave_clan(ctx):
    name = has_clan(ctx.author.id)
    if not name:
        await ctx.send("❌ You don't have a clan!")
        return
    clan = data["clans"][name]
    if clan["leader"] == str(ctx.author.id):
        await ctx.send(f"❌ You are the leader of **{name}**! You can't leave, use `$dc` to delete the clan.")
        return
    await remove_from_clan(ctx.guild, ctx.author, name)
    await ctx.send(f"✅ You left clan **{name}**")

# ================= CO-LEADER =================
@bot.command(aliases=["addcol", "co", "addco"])
async def add_coleader(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            await ctx.send("❌ You don't have a clan!")
            return
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("❌ This clan doesn't exist!")
        return
    clan = data["clans"][name]
    if clan["leader"] != str(ctx.author.id) and not is_admin(ctx):
        await ctx.send("❌ Only the leader can add a co-leader!")
        return
    if str(member.id) not in clan["members"]:
        await ctx.send(f"❌ This member is not in your clan! Add him first with `$add @user`")
        return
    if str(member.id) == clan["leader"]:
        await ctx.send("❌ He is already the leader!")
        return
    co = clan.get("co_leaders", [])
    if str(member.id) in co:
        await ctx.send("❌ This member is already a co-leader!")
        return
    if len(co) >= 5:
        await ctx.send("❌ You reached max 5 co-leaders!")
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
    await ctx.send(f"✅ {member.mention} is now a co-leader in clan **{name}** + got role 🛡️ • Co-Leader")

@bot.command(aliases=["rco", "cokick"])
async def remove_coleader(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            await ctx.send("❌ You don't have a clan!")
            return
    name = name.upper()
    clan = data["clans"][name]
    if clan["leader"] != str(ctx.author.id):
        await ctx.send("❌ Only the leader!")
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
        await ctx.send(f"✅ {member.mention} removed from co-leaders and role removed")
    else:
        await ctx.send("❌ This member is not a co-leader!")

# ================= ACCEPT / DECLINE =================
@bot.command(aliases=["a"])
async def accept(ctx, name: str = None):
    if name is None:
        pending = data.get("pending_invites", {}).get(str(ctx.author.id))
        if not pending:
            await ctx.send("❌ You don't have an invite!")
            return
        name = pending["clan"]
    name = name.upper()
    pending = data.get("pending_invites", {}).get(str(ctx.author.id))
    if not pending or pending["clan"] != name:
        await ctx.send("❌ You don't have an invite for this clan!")
        return
    if name not in data["clans"]:
        await ctx.send("❌ This clan doesn't exist!")
        return
    if not ctx.author.voice or not ctx.author.voice.channel:
        await ctx.send(f"❌ You must be in a voice channel to accept!\nJoin any voice channel and type `$a` again")
        return
    clan = data["clans"][name]
    if has_clan(ctx.author.id):
        await ctx.send("❌ You already have another clan!")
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
    if clan.get("role_id"):
        cro = ctx.guild.get_role(clan["role_id"])
        if cro:
            try:
                await ctx.author.add_roles(cro)
            except:
                pass
    await set_tag(ctx.author, tag)
    await ctx.send(f"✅ {ctx.author.mention} accepted the invite and joined clan **{name}** - TAG **{stylize(tag)}** added")

@bot.command(aliases=["d"])
async def decline(ctx, name: str = None):
    if name is None:
        pending = data.get("pending_invites", {}).get(str(ctx.author.id))
        if not pending:
            await ctx.send("❌ You don't have an invite!")
            return
        name = pending["clan"]
    name = name.upper()
    pending = data.get("pending_invites", {}).get(str(ctx.author.id))
    if not pending or pending["clan"] != name:
        await ctx.send("❌ You don't have an invite for this clan!")
        return
    del data["pending_invites"][str(ctx.author.id)]
    save_data()
    await ctx.send(f"❌ {ctx.author.mention} declined the invite for clan **{name}**")

# ================= INFO / MYCLAN / TOP / VS =================
@bot.command(aliases=["info"])
async def clan_info(ctx, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            await ctx.send("❌ You don't have a clan! Use `$info CLANNAME`")
            return
    name = name.upper()
    if name not in data["clans"]:
        await ctx.send("❌ This clan doesn't exist!")
        return
    clan = data["clans"][name]
    total = get_clan_hours(clan)
    co_list = clan.get("co_leaders", [])
    co_text = ", ".join([f"<@{uid}>" for uid in co_list]) if co_list else "None"
    created = clan.get("created_at", time.time())
    days = int((time.time() - created) // 86400)
    if days == 0:
        created_text = "Today"
    elif days == 1:
        created_text = "1 day ago"
    elif days == 7:
        created_text = "1 week ago"
    else:
        created_text = f"{days} days ago"
    voice_ch = ctx.guild.get_channel(clan.get("voice_id")) if clan.get("voice_id") else None
    text_ch = ctx.guild.get_channel(clan.get("text_id")) if clan.get("text_id") else None
    role = ctx.guild.get_role(clan.get("role_id")) if clan.get("role_id") else None
    embed = discord.Embed(title=f"{name}", color=0x2b2d31)
    if clan.get("pic"):
        embed.set_thumbnail(url=clan["pic"])
    elif ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    embed.add_field(name="Name", value=f"`{name}`", inline=False)
    embed.add_field(name="Leader", value=f"<@{clan['leader']}>", inline=False)
    embed.add_field(name="ID", value=f"`{clan.get('clan_id', '-----')}`", inline=False)
    embed.add_field(name="Voice Channel", value=voice_ch.mention if voice_ch else "None", inline=False)
    embed.add_field(name="Text Channel", value=text_ch.mention if text_ch else "None", inline=False)
    embed.add_field(name="Role", value=role.mention if role else f"@{name}", inline=False)
    embed.add_field(name="Created", value=f"`{created_text}`", inline=False)
    embed.add_field(name="Members", value=f"`{len(clan['members'])}/500`", inline=False)
    embed.add_field(name="Total Time", value=f"`{format_time(total)}`", inline=False)
    embed.add_field(name=f"Co-Leaders ({len(co_list)}/5)", value=co_text, inline=False)
    embed.set_footer(text=f"Color: {clan.get('clan_id', '')} | Today at {time.strftime('%I:%M %p')}")
    await ctx.send(embed=embed)

@bot.command(aliases=["myclan", "my"])
async def my_clan(ctx):
    name = has_clan(ctx.author.id)
    if not name:
        await ctx.send("❌ You don't have a clan yet!")
        return
    await ctx.invoke(bot.get_command("clan_info"), name=name)

class LeaderboardView(discord.ui.View):
    def __init__(self, ctx, sorted_clans):
        super().__init__(timeout=120)
        self.ctx = ctx
        self.sorted_clans = sorted_clans
        self.page = 0
    def get_embed(self):
        start = self.page * 10
        page_clans = self.sorted_clans[start:start+10]
        embed = discord.Embed(title="Clan Leaderboard", color=0x2b2d31)
        if self.ctx.guild.icon:
            embed.set_thumbnail(url=self.ctx.guild.icon.url)
        desc = ""
        suffix = ["st", "nd", "rd", "th", "th", "th", "th", "th", "th", "th"]
        for i, (name, clan) in enumerate(page_clans):
            pos = start + i + 1
            sfx = suffix[(pos-1) % 10] if pos not in [11,12,13] else "th"
            total = get_clan_hours(clan)
            role = self.ctx.guild.get_role(clan.get("role_id")) if clan.get("role_id") else None
            role_text = role.mention if role else f"@{name}"
            desc += f"**{pos}{sfx} {role_text} - {format_time(total)} | ID: {clan.get('clan_id', '-----')}**\n"
        embed.description = desc
        total_pages = (len(self.sorted_clans) + 9) // 10
        embed.set_footer(text=f"Page {self.page+1}/{total_pages} | Total Clans: {len(self.sorted_clans)} | Today at {time.strftime('%I:%M %p')}")
        return embed
    @discord.ui.button(label="Previous", style=discord.ButtonStyle.grey)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page > 0:
            self.page -= 1
            await interaction.response.edit_message(embed=self.get_embed(), view=self)
        else:
            await interaction.response.defer()
    @discord.ui.button(label="Close", style=discord.ButtonStyle.red)
    async def close_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()
    @discord.ui.button(label="Next", style=discord.ButtonStyle.grey)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        total_pages = (len(self.sorted_clans) + 9) // 10
        if self.page < total_pages - 1:
            self.page += 1
            await interaction.response.edit_message(embed=self.get_embed(), view=self)
        else:
            await interaction.response.defer()

@bot.command(aliases=["lb", "top", "topclans", "leaderboard"])
async def top_clans(ctx):
    sorted_clans = sorted(data["clans"].items(), key=lambda x: get_clan_hours(x[1]), reverse=True)
    if not sorted_clans:
        await ctx.send("❌ No clans yet!")
        return
    view = LeaderboardView(ctx, sorted_clans)
    await ctx.send(embed=view.get_embed(), view=view)

@bot.command(aliases=["vs"])
async def vs_clans(ctx):
    await ctx.invoke(bot.get_command("top_clans"))

@bot.command(aliases=["li", "topinv"])
async def top_invites(ctx):
    sorted_inv = sorted(data["invites"].items(), key=lambda x: x[1], reverse=True)
    msg = "**Top Invites:**\n"
    for i, (uid, count) in enumerate(sorted_inv[:10], 1):
        msg += f"{i}. <@{uid}> - {count} invites\n"
    await ctx.send(msg)

bot.run(TOKEN)
