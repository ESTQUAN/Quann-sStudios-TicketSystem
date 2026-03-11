"""
╔══════════════════════════════════════════════════════════════════╗
║         Quann's Studios  |  Ticket System                        ║
║         Designed for Atlanta District WL setup bot              ║
╚══════════════════════════════════════════════════════════════════╝

HOW TO RUN:
  1. Run quanns_city_setup.py FIRST to build the server
  2. Then run this bot with the SAME token + server ID
  3. It will slot into your existing channels automatically
"""

import discord
from discord.ext import commands, tasks
from discord.ui import Select, View, Button
import asyncio
import datetime
import json
import os

print("╔══════════════════════════════════════╗")
print("║   QUANN'S STUDIOS — TICKET SYSTEM   ║")
print("╚══════════════════════════════════════╝\n")

TOKEN    = input("🔑 Paste your bot token: ").strip()
GUILD_ID = int(input("🏠 Paste your Server ID: ").strip())

print("\n⚙️  Finding your existing channels...\n")

# ── These match exactly what quanns_city_setup.py creates ─────────
PANEL_CHANNEL_NAME      = "open-ticket"       # 🎫・open-ticket
TRANSCRIPT_CHANNEL_NAME = "ticket-logs"       # 🎫・ticket-logs
TICKET_ARCHIVE_NAME     = "ticket-archive"    # 📂・ticket-archive

# Ticket categories will be created INSIDE the existing 🎫 TICKETS category
TICKETS_CATEGORY_NAME   = "── ✦ 🎫 TICKETS ✦ ──"
LOGS_CATEGORY_NAME      = "── ✦ 📋 LOGS ✦ ──"

# Staff role from setup bot
STAFF_ROLE_NAME         = "❰⚔❱ Moderator"   # change if you want a different role to manage tickets

# ── Runtime config ─────────────────────────────────────────────────
CONFIG = {
    "panel_channel_id":      None,
    "transcript_channel_id": None,
    "categories":            {},
    "staff_role_id":         None,
}

AUTO_CLOSE_DAYS = 7
PRIORITY_USERS  = []

COLOR_MAIN    = 0xFF4500
COLOR_SUCCESS = 0x2ECC71
COLOR_DANGER  = 0xE74C3C
COLOR_INFO    = 0x3498DB
COLOR_GOLD    = 0xF1C40F

TICKETS_FILE = "tickets.json"

def load_tickets():
    if os.path.exists(TICKETS_FILE):
        with open(TICKETS_FILE, "r") as f:
            return json.load(f)
    return {}

def save_tickets(data):
    with open(TICKETS_FILE, "w") as f:
        json.dump(data, f, indent=2)

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

# ─────────────────────────────────────────────
#              SLOT INTO EXISTING SERVER
# ─────────────────────────────────────────────

async def find_and_setup(guild: discord.Guild):
    print(f"🔍 Scanning server: {guild.name}")

    # ── Find panel channel ──
    for c in guild.text_channels:
        if PANEL_CHANNEL_NAME in c.name.lower():
            CONFIG["panel_channel_id"] = c.id
            print(f"✅ Found panel channel: #{c.name}")
            break

    # ── Find transcript/logs channel ──
    for c in guild.text_channels:
        if TRANSCRIPT_CHANNEL_NAME in c.name.lower():
            CONFIG["transcript_channel_id"] = c.id
            print(f"✅ Found transcript channel: #{c.name}")
            break

    # ── Find staff role ──
    for r in guild.roles:
        if STAFF_ROLE_NAME in r.name:
            CONFIG["staff_role_id"] = r.id
            print(f"✅ Found staff role: {r.name}")
            break

    # ── Find or create ticket sub-categories inside 🎫 TICKETS ──
    tickets_category = None
    for cat in guild.categories:
        if "ticket" in cat.name.lower():
            tickets_category = cat
            break

    if not tickets_category:
        print("⚠️  Could not find TICKETS category — creating it...")
        tickets_category = await guild.create_category("── ✦ 🎫 TICKETS ✦ ──")

    # ── Build staff overwrites matching setup bot style ──
    staff_role = guild.get_role(CONFIG["staff_role_id"]) if CONFIG["staff_role_id"] else None
    staff_ow = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me:           discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
    }
    if staff_role:
        staff_ow[staff_role] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, manage_channels=True, manage_messages=True
        )

    # ── Create ticket sub-categories ──
    sub_cats = {
        "support":      "🎫 Support Tickets",
        "ban_appeal":   "🔨 Ban Appeals",
        "staff_report": "📋 Staff Reports",
        "donation":     "💎 Donation Tickets",
    }

    for key, name in sub_cats.items():
        existing = discord.utils.get(guild.categories, name=name)
        if existing:
            CONFIG["categories"][key] = existing.id
            print(f"✅ Found category: {name}")
        else:
            new_cat = await guild.create_category(name, overwrites=staff_ow)
            CONFIG["categories"][key] = new_cat.id
            print(f"✅ Created category: {name}")
        await asyncio.sleep(0.3)

    # ── Post ticket panel ──
    panel_ch = guild.get_channel(CONFIG["panel_channel_id"])
    if panel_ch:
        # Wipe old messages and post fresh panel
        await panel_ch.purge(limit=10)
        embed = discord.Embed(
            title="🎫 Atlanta District WL — Support Center",
            description=(
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "Need help? Open a ticket below!\n\n"
                "🎫 **Support** — General help & questions\n"
                "🔨 **Ban Appeal** — Appeal a ban or punishment\n"
                "📋 **Staff Report** — Report a staff member\n"
                "💎 **Donation** — Donation issues & perks\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "👇 Select a category from the dropdown below."
            ),
            color=COLOR_MAIN,
            timestamp=datetime.datetime.now(datetime.timezone.utc)
        )
        embed.set_footer(
            text="Atlanta District WL • Ticket System",
            icon_url=guild.icon.url if guild.icon else None
        )
        await panel_ch.send(embed=embed, view=TicketPanelView())
        print(f"✅ Ticket panel posted in #{panel_ch.name}")
    else:
        print("⚠️  Could not find open-ticket channel to post panel!")

    print(f"\n✅ Ticket system ready! Panel is live in #{PANEL_CHANNEL_NAME}")
    print("💡 Give staff the '❰⚔❱ Moderator' role to manage tickets!\n")

# ─────────────────────────────────────────────
#              VIEWS
# ─────────────────────────────────────────────

class TicketTypeSelect(Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Support",      value="support",      description="General help & questions",   emoji="🎫"),
            discord.SelectOption(label="Ban Appeal",   value="ban_appeal",   description="Appeal a ban or punishment", emoji="🔨"),
            discord.SelectOption(label="Staff Report", value="staff_report", description="Report a staff member",      emoji="📋"),
            discord.SelectOption(label="Donation",     value="donation",     description="Donation issues & perks",    emoji="💎"),
        ]
        super().__init__(
            placeholder="📂 Select a ticket type...",
            min_values=1, max_values=1,
            options=options,
            custom_id="ticket_type_select"
        )

    async def callback(self, interaction: discord.Interaction):
        await create_ticket(interaction, self.values[0])

class TicketPanelView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketTypeSelect())

class TicketControlView(View):
    def __init__(self, ticket_id):
        super().__init__(timeout=None)
        self.ticket_id = ticket_id

    @discord.ui.button(label="🔒 Close", style=discord.ButtonStyle.danger,     custom_id="close_ticket")
    async def close_ticket(self, interaction, button):
        await handle_close_ticket(interaction, self.ticket_id)

    @discord.ui.button(label="📄 Transcript", style=discord.ButtonStyle.secondary, custom_id="save_transcript")
    async def transcript(self, interaction, button):
        await handle_transcript(interaction)

    @discord.ui.button(label="✋ Claim", style=discord.ButtonStyle.success,    custom_id="claim_ticket")
    async def claim(self, interaction, button):
        await handle_claim(interaction, self.ticket_id)

# ─────────────────────────────────────────────
#              CREATE TICKET
# ─────────────────────────────────────────────

async def create_ticket(interaction: discord.Interaction, ticket_type: str):
    guild, user = interaction.guild, interaction.user
    tickets = load_tickets()

    # Prevent duplicate open tickets of same type
    for ch_id, data in tickets.items():
        if data.get("user_id") == user.id and data.get("type") == ticket_type and data.get("open"):
            await interaction.response.send_message(
                f"❌ You already have an open **{ticket_type.replace('_',' ').title()}** ticket! <#{ch_id}>",
                ephemeral=True
            )
            return

    category    = guild.get_channel(CONFIG["categories"].get(ticket_type))
    staff_role  = guild.get_role(CONFIG["staff_role_id"]) if CONFIG["staff_role_id"] else None
    is_priority = user.id in PRIORITY_USERS
    ticket_num  = len(tickets) + 1
    channel_name = f"{'⭐' if is_priority else '🎫'}-{ticket_type.replace('_','-')}-{ticket_num}"

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        user:               discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True),
        guild.me:           discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
    }
    if staff_role:
        overwrites[staff_role] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, manage_channels=True, manage_messages=True
        )

    channel = await guild.create_text_channel(
        name=channel_name, category=category, overwrites=overwrites
    )

    tickets[str(channel.id)] = {
        "user_id":       user.id,
        "user_name":     str(user),
        "type":          ticket_type,
        "open":          True,
        "priority":      is_priority,
        "created_at":    datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "last_activity": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "claimed_by":    None,
    }
    save_tickets(tickets)

    type_info = {
        "support":      ("🎫 Support Ticket",  COLOR_INFO,    "Describe your issue and a staff member will assist you shortly."),
        "ban_appeal":   ("🔨 Ban Appeal",       COLOR_DANGER,  "Provide your IGN, ban reason, and why you should be unbanned."),
        "staff_report": ("📋 Staff Report",     COLOR_GOLD,    "Provide the staff member's name, date/time, and full details."),
        "donation":     ("💎 Donation Support", COLOR_SUCCESS, "Provide your donation receipt and the perks you're claiming."),
    }
    title, color, instructions = type_info[ticket_type]
    priority_text = "\n⭐ **PRIORITY TICKET**" if is_priority else ""

    embed = discord.Embed(
        title=title,
        description=(
            f"Welcome {user.mention}!{priority_text}\n\n"
            f"**Instructions:**\n{instructions}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📅 Opened: <t:{int(datetime.datetime.now(datetime.timezone.utc).timestamp())}:F>\n"
            f"🔢 Ticket #`{ticket_num}` | 📂 `{ticket_type.replace('_',' ').title()}`\n"
            f"━━━━━━━━━━━━━━━━━━━━━━"
        ),
        color=color,
        timestamp=datetime.datetime.now(datetime.timezone.utc)
    )
    embed.set_thumbnail(url=user.display_avatar.url)
    embed.set_footer(
        text="Atlanta District WL • Ticket System",
        icon_url=guild.icon.url if guild.icon else None
    )

    mention = f"{user.mention} {staff_role.mention}" if staff_role else user.mention
    await channel.send(content=mention, embed=embed, view=TicketControlView(str(channel.id)))
    await interaction.response.send_message(f"✅ Ticket created! {channel.mention}", ephemeral=True)

# ─────────────────────────────────────────────
#              CLOSE / TRANSCRIPT / CLAIM
# ─────────────────────────────────────────────

async def handle_close_ticket(interaction, ticket_id):
    tickets = load_tickets()
    if ticket_id not in tickets:
        await interaction.response.send_message("❌ Ticket not found.", ephemeral=True)
        return

    await handle_transcript(interaction, auto=True)

    embed = discord.Embed(
        title="🔒 Ticket Closed",
        description=f"Closed by {interaction.user.mention}\n📄 Transcript saved.\n🗑️ Deleting in 5 seconds.",
        color=COLOR_DANGER,
        timestamp=datetime.datetime.now(datetime.timezone.utc)
    )
    await interaction.response.send_message(embed=embed)
    tickets[ticket_id]["open"] = False
    save_tickets(tickets)
    await asyncio.sleep(5)
    await interaction.channel.delete()

async def handle_transcript(interaction, auto=False):
    channel, guild = interaction.channel, interaction.guild
    messages = []
    async for msg in channel.history(limit=500, oldest_first=True):
        messages.append(f"[{msg.created_at.strftime('%Y-%m-%d %H:%M:%S')}] {msg.author}: {msg.content}")

    filename = f"transcript-{channel.name}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"ATLANTA DISTRICT WL — TICKET TRANSCRIPT\nChannel: #{channel.name}\n{'='*50}\n\n")
        f.write("\n".join(messages))

    tc = guild.get_channel(CONFIG["transcript_channel_id"])
    if tc:
        embed = discord.Embed(
            title="📄 Ticket Transcript",
            description=f"**#{channel.name}** | {len(messages)} messages",
            color=COLOR_INFO,
            timestamp=datetime.datetime.now(datetime.timezone.utc)
        )
        embed.set_footer(text="Atlanta District WL • Ticket System")
        await tc.send(embed=embed, file=discord.File(filename))
    os.remove(filename)

    if not auto:
        await interaction.response.send_message("📄 Transcript saved!", ephemeral=True)

async def handle_claim(interaction, ticket_id):
    tickets = load_tickets()
    ticket  = tickets.get(ticket_id)
    if not ticket:
        await interaction.response.send_message("❌ Not found.", ephemeral=True)
        return
    if ticket.get("claimed_by"):
        await interaction.response.send_message(
            f"❌ Already claimed by <@{ticket['claimed_by']}>", ephemeral=True
        )
        return
    tickets[ticket_id]["claimed_by"] = interaction.user.id
    save_tickets(tickets)
    await interaction.response.send_message(
        embed=discord.Embed(
            description=f"✅ {interaction.user.mention} claimed this ticket!",
            color=COLOR_SUCCESS
        )
    )

# ─────────────────────────────────────────────
#              AUTO CLOSE
# ─────────────────────────────────────────────

@tasks.loop(hours=24)
async def auto_close_check():
    if AUTO_CLOSE_DAYS == 0:
        return
    tickets = load_tickets()
    now   = datetime.datetime.now(datetime.timezone.utc)
    guild = bot.get_guild(GUILD_ID)
    if not guild:
        return
    for ch_id, data in list(tickets.items()):
        if not data.get("open"):
            continue
        last = datetime.datetime.fromisoformat(data.get("last_activity", data["created_at"]))
        if last.tzinfo is None:
            last = last.replace(tzinfo=datetime.timezone.utc)
        if (now - last).days >= AUTO_CLOSE_DAYS:
            ch = guild.get_channel(int(ch_id))
            if ch:
                await ch.send(embed=discord.Embed(
                    title="⏰ Auto-Closed",
                    description=f"Closed after {AUTO_CLOSE_DAYS} days of inactivity.",
                    color=COLOR_DANGER
                ))
                await asyncio.sleep(5)
                await ch.delete()
            tickets[ch_id]["open"] = False
    save_tickets(tickets)

# ─────────────────────────────────────────────
#              COMMANDS
# ─────────────────────────────────────────────

@bot.command(name="addpriority")
@commands.has_permissions(administrator=True)
async def add_priority(ctx, user: discord.Member):
    if user.id not in PRIORITY_USERS:
        PRIORITY_USERS.append(user.id)
        await ctx.send(f"⭐ {user.mention} given priority!", delete_after=5)
    else:
        await ctx.send("Already has priority.", delete_after=5)

@bot.command(name="removepriority")
@commands.has_permissions(administrator=True)
async def remove_priority(ctx, user: discord.Member):
    if user.id in PRIORITY_USERS:
        PRIORITY_USERS.remove(user.id)
        await ctx.send(f"✅ Removed priority from {user.mention}.", delete_after=5)

@bot.command(name="setautoclose")
@commands.has_permissions(administrator=True)
async def set_auto_close(ctx, days: int):
    global AUTO_CLOSE_DAYS
    AUTO_CLOSE_DAYS = days
    await ctx.send(
        f"✅ Auto-close set to **{days} days**." if days else "✅ Auto-close **disabled**.",
        delete_after=5
    )

@bot.command(name="ticketstats")
@commands.has_permissions(administrator=True)
async def ticket_stats(ctx):
    tickets = load_tickets()
    open_t  = sum(1 for t in tickets.values() if t.get("open"))
    embed   = discord.Embed(title="📊 Ticket Stats", color=COLOR_MAIN)
    embed.add_field(name="Total",  value=f"`{len(tickets)}`",         inline=True)
    embed.add_field(name="Open",   value=f"`{open_t}`",               inline=True)
    embed.add_field(name="Closed", value=f"`{len(tickets)-open_t}`",  inline=True)
    embed.add_field(name="Auto-Close", value=f"`{AUTO_CLOSE_DAYS} days`" if AUTO_CLOSE_DAYS else "`Disabled`", inline=True)
    await ctx.send(embed=embed)

# ─────────────────────────────────────────────
#              EVENTS
# ─────────────────────────────────────────────

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")
    guild = bot.get_guild(GUILD_ID)
    if guild:
        await find_and_setup(guild)
    auto_close_check.start()
    bot.add_view(TicketPanelView())

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    tickets = load_tickets()
    ch_id = str(message.channel.id)
    if ch_id in tickets and tickets[ch_id].get("open"):
        tickets[ch_id]["last_activity"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        save_tickets(tickets)
    await bot.process_commands(message)

bot.run(TOKEN)
