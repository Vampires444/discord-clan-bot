import discord
from discord.ext import commands
import json, os, time, asyncio, random, base64, aiohttp

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix=["$", "&", "!"], intents=intents)

TOKEN = os.getenv("DISCORD_TOKEN")
LOGS_CHANNEL_NAME = "📋・clan-apply-logs"
DATA_FILE = os.getenv("DATA_FILE", "data.json")
COLEADER_ROLE_NAME = "🛡️ • Co-Leader"
LEADER_ROLE_NAME = "🛠️・Clan Leader"

FANCY_MAP = {
    'A':'𝘼','B':'𝘽','C':'𝘾','D':'𝘿','E':'𝙀','F':'𝙁','G':'𝙂','H':'𝙃','I':'𝙄','J':'𝙅','K':'𝙆','L':'𝙇','M':'𝙈','N':'𝙉','O':'𝙊','P':'𝙋','Q':'𝙌','R':'𝙍','S':'𝙎','T':'𝙏','U':'𝙐','V':'𝙑','W':'𝙒','X':'𝙓','Y':'𝙔','Z':'𝙕',
    'a':'𝙖','b':'𝙗','c':'𝙘','d':'𝙙','e':'𝙚','f':'𝙛','g':'𝙜','h':'𝙝','i':'𝙞','j':'𝙟','k':'𝙠','l':'𝙡','m':'𝙢','n':'𝙣','o':'𝙤','p':'𝙥','q':'𝙦','r':'𝙧','s':'𝙨','t':'𝙩','u':'𝙪','v':'𝙫','w':'𝙬','x':'𝙭','y':'𝙮','z':'𝙯',
    '0':'𝟬','1':'𝟭','2':'𝟮','3':'𝟯','4':'𝟰','5':'𝟱','6':'𝟲','7':'𝟳','8':'𝟴','9':'𝟵'
}
def stylize(text):
    return ''.join(FANCY_MAP.get(c, c) for c in text)

def normalize_name(name):
    return name.upper().strip().replace(" ", "-")

def load_data():
    d = {}
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                d = json.load(f)
        except:
            d = {}
    for k, v in {"clans": {}, "invites": {}, "voice": {}, "pending_invites": {}}.items():
        d.setdefault(k, v)
    return d

def save_data():
    folder = os.path.dirname(DATA_FILE)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

data = load_data()
voice_start = {}
voice_loop_started = False

def format_time(seconds):
    return f"{int(seconds//3600)}h {int((seconds%3600)//60)}m {int(seconds%60)}s"

@bot.event
async def on_ready():
    global voice_loop_started
    print(f"Logged in as {bot.user}")
    bot.add_view(ClanApplyView())
    bot.add_dynamic_items(ApplyDecisionButton)
    for guild in bot.guilds:
        for member in guild.members:
            data["invites"].setdefault(str(member.id), 0)
            if member.voice and member.voice.channel:
                voice_start[str(member.id)] = time.time()
    save_data()
    if not voice_loop_started:
        voice_loop_started = True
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
    data["invites"].setdefault(str(member.id), 0)
    save_data()

@bot.event
async def on_member_remove(member):
    data["invites"].pop(str(member.id), None)
    save_data()

@bot.event
async def on_voice_state_update(member, before, after):
    uid = str(member.id)
    if before.channel:
        start = voice_start.pop(uid, None)
        if start:
            data["voice"][uid] = data["voice"].get(uid, 0) + (time.time() - start)
            save_data()
    if after.channel:
        voice_start[uid] = time.time()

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
        return name.split(" | ", 1)[1].strip()
    if "  " in name:
        first, rest = name.split("  ", 1)
        if len(first.strip()) <= 10 and rest.strip():
            return rest.strip()
    return name.strip()

async def set_tag(member, tag):
    try:
        await member.edit(nick=f"{stylize(tag)}  {clean_nick(member)}"[:32])
        return True
    except:
        return False

def get_member_hours(uid):
    total = data["voice"].get(str(uid), 0)
    if str(uid) in voice_start:
        total += time.time() - voice_start[str(uid)]
    return total

def get_clan_hours(clan):
    return sum(get_member_hours(mid) for mid in clan["members"])

def can_manage_clan(ctx, clan):
    return is_admin(ctx) or clan["leader"] == str(ctx.author.id) or str(ctx.author.id) in clan.get("co_leaders", [])

async def remove_from_clan(guild, member, clan_name):
    clan = data["clans"][clan_name]
    if str(member.id) in clan["members"]:
        clan["members"].remove(str(member.id))
    if str(member.id) in clan.get("co_leaders", []):
        clan["co_leaders"].remove(str(member.id))
        role = discord.utils.get(guild.roles, name=COLEADER_ROLE_NAME)
        if role:
            try: await member.remove_roles(role)
            except: pass
    if clan.get("role_id"):
        cro = guild.get_role(clan["role_id"])
        if cro:
            try: await member.remove_roles(cro)
            except: pass
    save_data()
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
        if ch_id:
            ch = guild.get_channel(ch_id)
            if ch:
                try: await ch.set_permissions(member, overwrite=None)
                except: pass
    try: await member.edit(nick=clean_nick(member))
    except: pass

async def create_clan_for_member(guild, member, name, tag):
    name = normalize_name(name)
    tag = tag.upper().strip()
    category = next((c for c in guild.categories if "CLAN ROOMS" in c.name), None)
    if category is None:
        return None, None, "❌ Category CLAN ROOMS not found!"
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True, speak=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True)
    }
    clan_role = text_ch = voice_ch = None
    try:
        clan_role = await guild.create_role(name=name, hoist=True)
        text_ch = await guild.create_text_channel(name, category=category, overwrites=overwrites)
        voice_ch = await guild.create_voice_channel(name, category=category, overwrites=overwrites)
        try: await member.add_roles(clan_role)
        except: pass
        clan_id = random.randint(10000, 99999)
        while any(c.get("clan_id") == clan_id for c in data["clans"].values()):
            clan_id = random.randint(10000, 99999)
        data["clans"][name] = {
            "leader": str(member.id), "co_leaders": [], "members": [str(member.id)],
            "tag": tag, "text_id": text_ch.id, "voice_id": voice_ch.id,
            "role_id": clan_role.id, "clan_id": clan_id, "created_at": time.time(), "pic": None
        }
        save_data()
    except Exception as e:
        for obj in [voice_ch, text_ch, clan_role]:
            if obj:
                try: await obj.delete()
                except: pass
        data["clans"].pop(name, None)
        return None, None, f"❌ Error creating clan: {e}"
    await set_tag(member, tag)
    return text_ch, voice_ch, None

class InviteView(discord.ui.View):
    def __init__(self, member_id, clan_name):
        super().__init__(timeout=30)
        self.member_id, self.clan_name, self.message = member_id, clan_name, None
    async def on_timeout(self):
        data.get("pending_invites", {}).pop(str(self.member_id), None)
        save_data()
        if self.message:
            try: await self.message.edit(content="⏰ This invitation has expired (30s)", embed=None, view=None)
            except: pass
    @discord.ui.button(label="Accept", style=discord.ButtonStyle.green)
    async def accept_btn(self, interaction, button):
        if interaction.user.id != self.member_id:
            return await interaction.response.send_message("❌ This invite is not for you!", ephemeral=True)
        if not interaction.user.voice or not interaction.user.voice.channel:
            return await interaction.response.send_message("❌ You must be in a voice channel to accept!", ephemeral=True)
        name = self.clan_name
        if name not in data["clans"]:
            return await interaction.response.send_message("❌ This clan doesn't exist!", ephemeral=True)
        if has_clan(interaction.user.id):
            return await interaction.response.send_message("❌ You already have another clan!", ephemeral=True)
        clan = data["clans"][name]
        clan["members"].append(str(interaction.user.id))
        data["pending_invites"].pop(str(interaction.user.id), None)
        save_data()
        tag = clan.get("tag", name)
        for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
            ch = interaction.guild.get_channel(ch_id) if ch_id else None
            if ch:
                await ch.set_permissions(interaction.user, view_channel=True, send_messages=True, connect=True, speak=True)
        if clan.get("role_id"):
            cro = interaction.guild.get_role(clan["role_id"])
            if cro:
                try: await interaction.user.add_roles(cro)
                except: pass
        await set_tag(interaction.user, tag)
        await interaction.response.send_message(f"✅ You joined clan **{name}** - TAG **{stylize(tag)}** added!", ephemeral=True)
        if self.message:
            try: await self.message.edit(content=f"✅ {interaction.user.mention} accepted the invite for **{name}**", embed=None, view=None)
            except: pass
        self.stop()
    @discord.ui.button(label="Decline", style=discord.ButtonStyle.red)
    async def decline_btn(self, interaction, button):
        if interaction.user.id != self.member_id:
            return await interaction.response.send_message("❌ This invite is not for you!", ephemeral=True)
        data["pending_invites"].pop(str(interaction.user.id), None)
        save_data()
        await interaction.response.send_message(f"❌ You declined the invite for **{self.clan_name}**", ephemeral=True)
        if self.message:
            try: await self.message.edit(content=f"❌ {interaction.user.mention} declined the invite for **{self.clan_name}**", embed=None, view=None)
            except: pass
        self.stop()

def enc(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")
def dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode()

class ApplyDecisionButton(discord.ui.DynamicItem[discord.ui.Button],
                          template=r"apply:(?P<action>accept|deny):(?P<uid>[0-9]+):(?P<name>[A-Za-z0-9_-]+):(?P<tag>[A-Za-z0-9_-]+)"):
    def __init__(self, action, user_id, clan_name, clan_tag):
        clan_name = normalize_name(clan_name)
        clan_tag = clan_tag.upper().strip()
        super().__init__(discord.ui.Button(
            label="Accept" if action == "accept" else "Deny",
            style=discord.ButtonStyle.green if action == "accept" else discord.ButtonStyle.red,
            emoji="✅" if action == "accept" else "❌",
            custom_id=f"apply:{action}:{user_id}:{enc(clan_name)}:{enc(clan_tag)}"
        ))
        self.action, self.user_id = action, int(user_id)
        self.clan_name, self.clan_tag = clan_name, clan_tag
    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["action"], int(match["uid"]), dec(match["name"]), dec(match["tag"]))
    async def callback(self, interaction):
        if not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("❌ Admin only!", ephemeral=True)
        member = interaction.guild.get_member(self.user_id)
        if self.action == "deny":
            await interaction.response.edit_message(content=f"❌ Denied by {interaction.user.mention}", view=None)
            if member:
                try: await member.send("❌ Application dyal Clan Leader trfdatt.")
                except: pass
            return
        role = discord.utils.get(interaction.guild.roles, name=LEADER_ROLE_NAME)
        if member is None or role is None:
            return await interaction.response.send_message("❌ User or role not found!", ephemeral=True)
        if has_clan(member.id):
            return await interaction.response.send_message("❌ This member already has a clan!", ephemeral=True)
        if self.clan_name in data["clans"]:
            return await interaction.response.send_message("❌ This clan already exists!", ephemeral=True)
        text_ch, voice_ch, error = await create_clan_for_member(interaction.guild, member, self.clan_name, self.clan_tag)
        if error:
            return await interaction.response.send_message(error, ephemeral=True)
        try: await member.add_roles(role)
        except: pass
        await interaction.response.edit_message(content=f"✅ Accepted by {interaction.user.mention} - Clan **{self.clan_name}** created for {member.mention}", view=None)
        try: await member.send(f"✅ Mabrouk! T9belti w tsawb lik clan **{self.clan_name}** direct. TAG: **{stylize(self.clan_tag)}**")
        except: pass

class ClanApplyModal(discord.ui.Modal, title="Clan Leader Application"):
    clan_name = discord.ui.TextInput(label="Chno smiyat clan?", placeholder="Example: MOROCCO", max_length=30)
    clan_tag = discord.ui.TextInput(label="Chno howa TAG?", placeholder="Example: MRC", max_length=5)
    experience = discord.ui.TextInput(label="Wach 3andek experience f clan?", placeholder="Jawb hna...", style=discord.TextStyle.paragraph, max_length=500)
    members = discord.ui.TextInput(label="Wach 3andek 7 members?", placeholder="Ah / La, w chhal 3andek?", max_length=100)
    async def on_submit(self, interaction):
        logs = discord.utils.get(interaction.guild.text_channels, name=LOGS_CHANNEL_NAME)
        if logs is None:
            return await interaction.response.send_message("❌ Logs channel not found!", ephemeral=True)
        embed = discord.Embed(title="🛠️ New Clan Leader Application", color=0x2b2d31)
        embed.add_field(name="User", value=interaction.user.mention, inline=False)
        embed.add_field(name="Chno smiyat clan?", value=self.clan_name.value, inline=False)
        embed.add_field(name="Chno howa TAG?", value=self.clan_tag.value, inline=False)
        embed.add_field(name="Wach 3andek experience f clan?", value=self.experience.value, inline=False)
        embed.add_field(name="Wach 3andek 7 members?", value=self.members.value, inline=False)
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        view = discord.ui.View(timeout=None)
        view.add_item(ApplyDecisionButton("accept", interaction.user.id, self.clan_name.value, self.clan_tag.value))
        view.add_item(ApplyDecisionButton("deny", interaction.user.id, self.clan_name.value, self.clan_tag.value))
        await logs.send(embed=embed, view=view)
        await interaction.response.send_message("✅ Application sent! Tsanna l'admin yjawbek.", ephemeral=True)

class ClanApplyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    @discord.ui.button(label="Apply Clan", style=discord.ButtonStyle.red, emoji="🛠️", custom_id="apply_clan_button")
    async def apply(self, interaction, button):
        if has_clan(interaction.user.id):
            return await interaction.response.send_message("❌ Nta deja 3andek clan!", ephemeral=True)
        await interaction.response.send_modal(ClanApplyModal())

@bot.command(aliases=["applyclanpanel", "clanapply"])
async def clan_apply_panel(ctx):
    if not is_admin(ctx):
        return await ctx.send("❌ Admin only!")
    embed = discord.Embed(
        title="👑 LAS VENTURAS",
        description="----------------------------\n🛡️ بغيتي تولي Clan Leader ؟\n----------------------------\n\n📋 المنصب: Clan Leader\n⏰ الحالة: التقديم مفتوح\n📌 الشروط: خاصك 7 members | أكتيف | تحترم القوانين\n\n👇 ورك على الزر لتحت و عمر الاستمارة",
        color=0xff0000
    )
    if ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    embed.set_footer(text="LAS VENTURAS • CLAN APPLICATION")
    if os.path.exists("panel.gif"):
        file = discord.File("panel.gif", filename="panel.gif")
        embed.set_image(url="attachment://panel.gif")
        await ctx.send(file=file, embed=embed, view=ClanApplyView())
    else:
        await ctx.send(embed=embed, view=ClanApplyView())

@bot.command(aliases=["cc"])
async def create_clan(ctx, name: str, tag: str):
    allowed_role = discord.utils.get(ctx.guild.roles, name=LEADER_ROLE_NAME)
    if allowed_role not in ctx.author.roles and not is_admin(ctx):
        return await ctx.send("❌ You don't have the 🛠️・Clan Leader role to create a clan!")
    if has_clan(ctx.author.id):
        return await ctx.send("❌ You already have a clan!")
    name = normalize_name(name)
    tag = tag.upper().strip()
    if name in data["clans"]:
        return await ctx.send("❌ This clan already exists!")
    text_ch, voice_ch, error = await create_clan_for_member(ctx.guild, ctx.author, name, tag)
    if error:
        return await ctx.send(error)
    await ctx.send(f"✅ Clan **{name}** created with TAG **{stylize(tag)}**\nCreated {text_ch.mention} and {voice_ch.mention} only for you")

@bot.command(aliases=["dc"])
async def delete_clan(ctx, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            return await ctx.send("❌ You don't have a clan!")
    name = normalize_name(name)
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    if data["clans"][name]["leader"] != str(ctx.author.id) and not is_admin(ctx):
        return await ctx.send("❌ You don't have permission!")
    clan = data["clans"][name]
    co_role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
    if co_role:
        for co_id in clan.get("co_leaders", []):
            m = ctx.guild.get_member(int(co_id))
            if m:
                try: await m.remove_roles(co_role)
                except: pass
    leader = ctx.guild.get_member(int(clan["leader"]))
    leader_role = discord.utils.get(ctx.guild.roles, name=LEADER_ROLE_NAME)
    if leader and leader_role:
        try: await leader.remove_roles(leader_role)
        except: pass
    if clan.get("role_id"):
        cro = ctx.guild.get_role(clan["role_id"])
        if cro:
            try: await cro.delete()
            except: pass
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
        ch = ctx.guild.get_channel(ch_id) if ch_id else None
        if ch:
            try: await ch.delete()
            except: pass
    for member_id in clan["members"]:
        member = ctx.guild.get_member(int(member_id))
        if member:
            try: await member.edit(nick=clean_nick(member))
            except: pass
    for uid in list(data.get("pending_invites", {}).keys()):
        if data["pending_invites"][uid].get("clan") == name:
            del data["pending_invites"][uid]
    del data["clans"][name]
    save_data()
    await ctx.send(f"✅ Clan **{name}** has been deleted")

@bot.command(aliases=["setpic", "clanpic", "setclanpic", "clanphoto"])
async def set_clan_pic(ctx, url: str = None):
    name = has_clan(ctx.author.id)
    if not name:
        return await ctx.send("❌ You don't have a clan!")
    clan = data["clans"][name]
    if clan["leader"] != str(ctx.author.id) and not is_admin(ctx):
        return await ctx.send("❌ Only the leader can change clan photo!")
    pic_url = ctx.message.attachments[0].url if ctx.message.attachments else url
    if not pic_url:
        return await ctx.send("❌ صيفط تصويرة ولا لينك!\nمثال: `&setpic` + تصويرة\nولا `&setpic https://...`")
    clan["pic"] = pic_url
    save_data()

    # تصويرة الكلان صغيرة حدا السمية في الشات
    icon_status = "❌ ما قدرتش نحطها حدا السمية، يمكن السيرفر ما عندوش Boost Level 2."
    try:
        role = ctx.guild.get_role(clan.get("role_id")) if clan.get("role_id") else None
        if role:
            await role.edit(hoist=True)
            if ctx.message.attachments:
                icon_bytes = await ctx.message.attachments[0].read()
            else:
                async with aiohttp.ClientSession() as session:
                    async with session.get(pic_url) as resp:
                        icon_bytes = await resp.read()
            await role.edit(display_icon=icon_bytes)
            icon_status = "✅ تصويرة الكلان ولات كتبان صغيرة حدا السمية في الشات."
    except Exception as e:
        icon_status = f"❌ ما قدرتش نحطها حدا السمية: `{e}`"

    embed = discord.Embed(title=f"✅ Clan {name} photo updated!", description=icon_status, color=0x2b2d31)
    if ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    embed.set_image(url=pic_url)
    await ctx.send(embed=embed)

@bot.command(aliases=["fix"])
async def fix_clans(ctx):
    if not is_admin(ctx):
        return await ctx.send("❌ Admin only!")
    fixed = 0
    category = next((c for c in ctx.guild.categories if "CLAN ROOMS" in c.name), None)
    if category:
        for name, clan in data["clans"].items():
            for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
                ch = ctx.guild.get_channel(ch_id) if ch_id else None
                if ch and ch.category_id != category.id:
                    try: await ch.edit(category=category)
                    except: pass
    for name, clan in data["clans"].items():
        changed = False
        if "clan_id" not in clan:
            clan["clan_id"] = random.randint(10000, 99999); changed = True
        if "created_at" not in clan:
            clan["created_at"] = time.time(); changed = True
        if "pic" not in clan:
            clan["pic"] = None; changed = True
        if "role_id" not in clan or not ctx.guild.get_role(clan["role_id"]):
            role = await ctx.guild.create_role(name=name, hoist=True)
            clan["role_id"] = role.id
            for mid in clan["members"]:
                m = ctx.guild.get_member(int(mid))
                if m:
                    try: await m.add_roles(role)
                    except: pass
            changed = True
        if changed:
            fixed += 1
    save_data()
    await ctx.send(f"✅ Fixed {fixed} clans! Now they have ID / Role / Created / Pic")

@bot.command(aliases=["add", "adduser"])
async def add_member(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            return await ctx.send("❌ You don't have a clan! Use `&adduser @user CLANNAME`")
    name = normalize_name(name)
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    clan = data["clans"][name]
    if not can_manage_clan(ctx, clan):
        return await ctx.send("❌ Only the leader and co-leaders can add members!")
    if str(member.id) in clan["members"]:
        return await ctx.send("❌ This member is already in this clan")
    if has_clan(member.id):
        return await ctx.send("❌ This member already has another clan!")
    if not member.voice or not member.voice.channel:
        return await ctx.send(f"❌ {member.mention} is not in any voice channel right now!\nHe must join a voice channel first so we can send him the invite for clan **{name}**")
    data.setdefault("pending_invites", {})[str(member.id)] = {"clan": name, "by": str(ctx.author.id)}
    save_data()
    embed = discord.Embed(title="Clan Invitation", description=f"{member.mention}, you have been invited to join **{name}**!\n\nInvited by: {ctx.author.mention}\n\nThis invitation expires in 30 seconds", color=0x2b2d31)
    if ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    if clan.get("pic"):
        embed.set_image(url=clan["pic"])
    embed.set_footer(text="This invitation expires in 30 seconds")
    view = InviteView(member.id, name)
    msg = await ctx.send(embed=embed, view=view)
    view.message = msg

@bot.command(aliases=["removeuser", "kick", "rm", "remove"])
async def remove_member(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            return await ctx.send("❌ You don't have a clan!")
    name = normalize_name(name)
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    clan = data["clans"][name]
    if not can_manage_clan(ctx, clan):
        return await ctx.send("❌ Only the leader and co-leaders can remove members!")
    if str(member.id) not in clan["members"]:
        return await ctx.send("❌ This member is not in this clan")
    if str(member.id) == clan["leader"]:
        return await ctx.send("❌ You can't remove the leader! He must use `$dc` to delete the clan.")
    await remove_from_clan(ctx.guild, member, name)
    await ctx.send(f"✅ {member.mention} removed from clan **{name}** and TAG removed")

@bot.command(aliases=["leave"])
async def leave_clan(ctx):
    name = has_clan(ctx.author.id)
    if not name:
        return await ctx.send("❌ You don't have a clan!")
    if data["clans"][name]["leader"] == str(ctx.author.id):
        return await ctx.send(f"❌ You are the leader of **{name}**! You can't leave, use `$dc` to delete the clan.")
    await remove_from_clan(ctx.guild, ctx.author, name)
    await ctx.send(f"✅ You left clan **{name}**")

@bot.command(aliases=["addcol", "co", "addco"])
async def add_coleader(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            return await ctx.send("❌ You don't have a clan!")
    name = normalize_name(name)
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    clan = data["clans"][name]
    if clan["leader"] != str(ctx.author.id) and not is_admin(ctx):
        return await ctx.send("❌ Only the leader can add a co-leader!")
    if str(member.id) not in clan["members"]:
        return await ctx.send("❌ This member is not in your clan! Add him first with `$add @user`")
    if str(member.id) == clan["leader"]:
        return await ctx.send("❌ He is already the leader!")
    co = clan.get("co_leaders", [])
    if str(member.id) in co:
        return await ctx.send("❌ This member is already a co-leader!")
    if len(co) >= 5:
        return await ctx.send("❌ You reached max 5 co-leaders!")
    co.append(str(member.id)); clan["co_leaders"] = co; save_data()
    role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
    if role:
        try: await member.add_roles(role)
        except: pass
    await ctx.send(f"✅ {member.mention} is now a co-leader in clan **{name}** + got role 🛡️ • Co-Leader")

@bot.command(aliases=["rco", "cokick"])
async def remove_coleader(ctx, member: discord.Member, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            return await ctx.send("❌ You don't have a clan!")
    name = normalize_name(name)
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    clan = data["clans"][name]
    if clan["leader"] != str(ctx.author.id) and not is_admin(ctx):
        return await ctx.send("❌ Only the leader!")
    co = clan.get("co_leaders", [])
    if str(member.id) in co:
        co.remove(str(member.id)); clan["co_leaders"] = co; save_data()
        role = discord.utils.get(ctx.guild.roles, name=COLEADER_ROLE_NAME)
        if role:
            try: await member.remove_roles(role)
            except: pass
        await ctx.send(f"✅ {member.mention} removed from co-leaders and role removed")
    else:
        await ctx.send("❌ This member is not a co-leader!")

@bot.command(aliases=["a"])
async def accept(ctx, name: str = None):
    if name is None:
        pending = data.get("pending_invites", {}).get(str(ctx.author.id))
        if not pending:
            return await ctx.send("❌ You don't have an invite!")
        name = pending["clan"]
    name = normalize_name(name)
    pending = data.get("pending_invites", {}).get(str(ctx.author.id))
    if not pending or pending["clan"] != name:
        return await ctx.send("❌ You don't have an invite for this clan!")
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    if not ctx.author.voice or not ctx.author.voice.channel:
        return await ctx.send("❌ You must be in a voice channel to accept!\nJoin any voice channel and type `$a` again")
    clan = data["clans"][name]
    if has_clan(ctx.author.id):
        del data["pending_invites"][str(ctx.author.id)]; save_data()
        return await ctx.send("❌ You already have another clan!")
    clan["members"].append(str(ctx.author.id))
    del data["pending_invites"][str(ctx.author.id)]; save_data()
    tag = clan.get("tag", name)
    for ch_id in [clan.get("text_id"), clan.get("voice_id")]:
        ch = ctx.guild.get_channel(ch_id) if ch_id else None
        if ch:
            await ch.set_permissions(ctx.author, view_channel=True, send_messages=True, connect=True, speak=True)
    if clan.get("role_id"):
        cro = ctx.guild.get_role(clan["role_id"])
        if cro:
            try: await ctx.author.add_roles(cro)
            except: pass
    await set_tag(ctx.author, tag)
    await ctx.send(f"✅ {ctx.author.mention} accepted the invite and joined clan **{name}** - TAG **{stylize(tag)}** added")

@bot.command(aliases=["d"])
async def decline(ctx, name: str = None):
    if name is None:
        pending = data.get("pending_invites", {}).get(str(ctx.author.id))
        if not pending:
            return await ctx.send("❌ You don't have an invite!")
        name = pending["clan"]
    name = normalize_name(name)
    pending = data.get("pending_invites", {}).get(str(ctx.author.id))
    if not pending or pending["clan"] != name:
        return await ctx.send("❌ You don't have an invite for this clan!")
    del data["pending_invites"][str(ctx.author.id)]; save_data()
    await ctx.send(f"❌ {ctx.author.mention} declined the invite for clan **{name}**")

@bot.command(aliases=["info"])
async def clan_info(ctx, name: str = None):
    if name is None:
        name = has_clan(ctx.author.id)
        if not name:
            return await ctx.send("❌ You don't have a clan! Use `$info CLANNAME`")
    name = normalize_name(name)
    if name not in data["clans"]:
        return await ctx.send("❌ This clan doesn't exist!")
    clan = data["clans"][name]
    co_list = clan.get("co_leaders", [])
    days = int((time.time() - clan.get("created_at", time.time())) // 86400)
    created_text = "Today" if days == 0 else "1 day ago" if days == 1 else "1 week ago" if days == 7 else f"{days} days ago"
    voice_ch = ctx.guild.get_channel(clan.get("voice_id")) if clan.get("voice_id") else None
    text_ch = ctx.guild.get_channel(clan.get("text_id")) if clan.get("text_id") else None
    role = ctx.guild.get_role(clan.get("role_id")) if clan.get("role_id") else None
    embed = discord.Embed(title=name, color=0x2b2d31)
    # تصويرة السيرفر صغيرة الفوق
    if ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    embed.add_field(name="Name", value=f"`{name}`", inline=False)
    embed.add_field(name="Leader", value=f"<@{clan['leader']}>", inline=False)
    embed.add_field(name="ID", value=f"`{clan.get('clan_id', '-----')}`", inline=False)
    embed.add_field(name="Voice Channel", value=voice_ch.mention if voice_ch else "None", inline=False)
    embed.add_field(name="Text Channel", value=text_ch.mention if text_ch else "None", inline=False)
    embed.add_field(name="Role", value=role.mention if role else f"@{name}", inline=False)
    embed.add_field(name="Created", value=f"`{created_text}`", inline=False)
    embed.add_field(name="Members", value=f"`{len(clan['members'])}/500`", inline=False)
    embed.add_field(name="Total Time", value=f"`{format_time(get_clan_hours(clan))}`", inline=False)
    embed.add_field(name=f"Co-Leaders ({len(co_list)}/5)", value=", ".join(f"<@{uid}>" for uid in co_list) if co_list else "None", inline=False)
    # تصويرة الكلان كبيرة لتحت من Co-Leaders
    if clan.get("pic"):
        embed.set_image(url=clan["pic"])
    embed.set_footer(text=f"Color: {clan.get('clan_id', '')} | Today at {time.strftime('%I:%M %p')}")
    await ctx.send(embed=embed)

@bot.command(aliases=["myclan", "my"])
async def my_clan(ctx):
    name = has_clan(ctx.author.id)
    if not name:
        return await ctx.send("❌ You don't have a clan yet!")
    await ctx.invoke(bot.get_command("clan_info"), name=name)

class LeaderboardView(discord.ui.View):
    def __init__(self, ctx, sorted_clans):
        super().__init__(timeout=120)
        self.ctx, self.sorted_clans, self.page = ctx, sorted_clans, 0
    def get_embed(self):
        start = self.page * 10
        embed = discord.Embed(title="Clan Leaderboard", color=0x2b2d31)
        if self.ctx.guild.icon:
            embed.set_thumbnail(url=self.ctx.guild.icon.url)
        desc, suffix = "", ["st","nd","rd","th","th","th","th","th","th","th"]
        for i, (name, clan) in enumerate(self.sorted_clans[start:start+10]):
            pos = start + i + 1
            sfx = suffix[(pos-1) % 10] if pos not in [11,12,13] else "th"
            role = self.ctx.guild.get_role(clan.get("role_id")) if clan.get("role_id") else None
            desc += f"**{pos}{sfx} {role.mention if role else '@'+name} - {format_time(get_clan_hours(clan))} | ID: {clan.get('clan_id', '-----')}**\n"
        embed.description = desc or "No clans"
        if os.path.exists("top.gif"):
            embed.set_image(url="attachment://top.gif")
        embed.set_footer(text=f"Page {self.page+1}/{(len(self.sorted_clans)+9)//10} | Total Clans: {len(self.sorted_clans)} | Today at {time.strftime('%I:%M %p')}")
        return embed
    async def edit_page(self, interaction):
        if os.path.exists("top.gif"):
            await interaction.response.edit_message(
                embed=self.get_embed(), view=self,
                attachments=[discord.File("top.gif", filename="top.gif")]
            )
        else:
            await interaction.response.edit_message(embed=self.get_embed(), view=self, attachments=[])
    @discord.ui.button(label="Previous", style=discord.ButtonStyle.grey)
    async def prev_btn(self, interaction, button):
        if self.page > 0:
            self.page -= 1
            await self.edit_page(interaction)
        else:
            await interaction.response.defer()
    @discord.ui.button(label="Close", style=discord.ButtonStyle.red)
    async def close_btn(self, interaction, button):
        await interaction.message.delete()
    @discord.ui.button(label="Next", style=discord.ButtonStyle.grey)
    async def next_btn(self, interaction, button):
        if self.page < (len(self.sorted_clans)+9)//10 - 1:
            self.page += 1
            await self.edit_page(interaction)
        else:
            await interaction.response.defer()

@bot.command(aliases=["lb", "top", "topclans", "leaderboard"])
async def top_clans(ctx):
    sorted_clans = sorted(data["clans"].items(), key=lambda x: get_clan_hours(x[1]), reverse=True)
    if not sorted_clans:
        return await ctx.send("❌ No clans yet!")
    view = LeaderboardView(ctx, sorted_clans)
    if os.path.exists("top.gif"):
        await ctx.send(file=discord.File("top.gif", filename="top.gif"), embed=view.get_embed(), view=view)
    else:
        await ctx.send(embed=view.get_embed(), view=view)

@bot.command(aliases=["vs"])
async def vs_clans(ctx):
    await ctx.invoke(bot.get_command("top_clans"))

@bot.command(aliases=["li", "topinv"])
async def top_invites(ctx):
    sorted_inv = sorted(data["invites"].items(), key=lambda x: x[1], reverse=True)
    msg = "**Top Invites:**\n" + "".join(f"{i}. <@{uid}> - {count} invites\n" for i, (uid, count) in enumerate(sorted_inv[:10], 1))
    await ctx.send(msg)

@bot.command(aliases=["savebackup"])
async def backup(ctx):
    if not is_admin(ctx):
        return await ctx.send("❌ Admin only!")
    if not os.path.exists(DATA_FILE):
        return await ctx.send("❌ data.json not found!")
    await ctx.send("📦 Backup dyal data.json", file=discord.File(DATA_FILE))

@bot.command()
async def recover(ctx):
    if not is_admin(ctx):
        return await ctx.send("❌ Admin only!")
    category = next((c for c in ctx.guild.categories if "CLAN ROOMS" in c.name), None)
    if not category:
        return await ctx.send("❌ Category CLAN ROOMS not found!")
    recovered = 0
    leader_role = discord.utils.get(ctx.guild.roles, name=LEADER_ROLE_NAME)
    for text_ch in category.text_channels:
        name = normalize_name(text_ch.name)
        if name in data["clans"]:
            continue
        voice_ch = discord.utils.get(category.voice_channels, name=text_ch.name)
        clan_role = discord.utils.get(ctx.guild.roles, name=name)
        members = []
        if clan_role:
            members = [str(m.id) for m in clan_role.members if not m.bot]
        if not members:
            members = [str(ctx.author.id)]
        leader = members[0]
        if leader_role:
            for uid in members:
                member = ctx.guild.get_member(int(uid))
                if member and leader_role in member.roles:
                    leader = uid
                    break
        clan_id = random.randint(10000, 99999)
        while any(c.get("clan_id") == clan_id for c in data["clans"].values()):
            clan_id = random.randint(10000, 99999)
        data["clans"][name] = {
            "leader": leader, "co_leaders": [], "members": members,
            "tag": name[:3], "text_id": text_ch.id,
            "voice_id": voice_ch.id if voice_ch else None,
            "role_id": clan_role.id if clan_role else None,
            "clan_id": clan_id, "created_at": time.time(), "pic": None
        }
        recovered += 1
    save_data()
    await ctx.send(f"✅ Recovered {recovered} clans!")

bot.run(TOKEN)
