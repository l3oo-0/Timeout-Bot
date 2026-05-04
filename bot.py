import discord
from discord.ext import commands, tasks
import aiosqlite
import time
import os

# ------------------------
# INTENTS
# ------------------------
intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix='?', intents=intents)

# ------------------------
# CONFIG
# ------------------------
DB_NAME = "timers.db"

ROLE_TO_REMOVE = "MEMBER"
ROLE_TO_ADD = "Timeout"
ALLOWED_ROLE = "Timeout Commands"

# ------------------------
# ROLE CHECK
# ------------------------
def has_allowed_role(ctx):
    return any(role.name == ALLOWED_ROLE for role in ctx.author.roles)

# ------------------------
# DATABASE SETUP
# ------------------------
async def setup_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS timers (
            user_id INTEGER,
            guild_id INTEGER,
            end_time INTEGER,
            removed_role_id TEXT
        )
        """)
        await db.commit()

# ------------------------
# READY EVENT
# ------------------------
@bot.event
async def on_ready():
    await setup_db()
    check_timers.start()
    print(f"Logged in as {bot.user}")

# ------------------------
# TIMER COMMAND
# ------------------------
@bot.command()
async def timer(ctx, member: discord.Member, minutes: int):

    if not has_allowed_role(ctx):
        await ctx.send("You don't have permission to use this command.")
        return

    guild = ctx.guild

    role_remove = discord.utils.get(guild.roles, name=ROLE_TO_REMOVE)
    role_add = discord.utils.get(guild.roles, name=ROLE_TO_ADD)

    removed_role_id = ""

    # Remove MEMBER
    if role_remove and role_remove in member.roles:
        await member.remove_roles(role_remove)
        removed_role_id = str(role_remove.id)

    # Add Timeout
    if role_add:
        await member.add_roles(role_add)

    end_time = int(time.time()) + (minutes * 60)

    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO timers VALUES (?, ?, ?, ?)",
            (member.id, guild.id, end_time, removed_role_id)
        )
        await db.commit()

    await ctx.send(f"{member.mention} timed out for {minutes} minutes.")

# ------------------------
# UNTIME COMMAND
# ------------------------
@bot.command()
async def untime(ctx, member: discord.Member):

    if not has_allowed_role(ctx):
        await ctx.send("You don't have permission to use this command.")
        return

    guild = ctx.guild

    role_remove = discord.utils.get(guild.roles, name=ROLE_TO_REMOVE)
    role_add = discord.utils.get(guild.roles, name=ROLE_TO_ADD)

    # Remove Timeout
    if role_add and role_add in member.roles:
        await member.remove_roles(role_add)

    # Restore MEMBER
    if role_remove:
        await member.add_roles(role_remove)

    # Remove from DB so it won’t re-trigger later
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "DELETE FROM timers WHERE user_id = ? AND guild_id = ?",
            (member.id, guild.id)
        )
        await db.commit()

    await ctx.send(f"{member.mention} has been un-timed.")

# ------------------------
# TIMER LOOP
# ------------------------
@tasks.loop(seconds=10)
async def check_timers():
    now = int(time.time())

    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute(
            "SELECT * FROM timers WHERE end_time <= ?",
            (now,)
        ) as cursor:
            rows = await cursor.fetchall()

        for user_id, guild_id, end_time, removed_role_id in rows:
            guild = bot.get_guild(guild_id)
            if not guild:
                continue

            member = guild.get_member(user_id)
            if not member:
                continue

            role_add = discord.utils.get(guild.roles, name=ROLE_TO_ADD)
            role_remove = discord.utils.get(guild.roles, name=ROLE_TO_REMOVE)

            # Remove Timeout
            if role_add and role_add in member.roles:
                await member.remove_roles(role_add)

            # Restore MEMBER
            if role_remove:
                await member.add_roles(role_remove)

            # Delete DB entry
            await db.execute(
                "DELETE FROM timers WHERE user_id = ? AND guild_id = ?",
                (user_id, guild_id)
            )
            await db.commit()

# ------------------------
# RUN BOT (RENDER SAFE)
# ------------------------
bot.run(os.getenv("MTUwMDkyNDg5MTkyMTM4MzQ1NQ.GMgWB5.roR-1tNhCrg3bBKN-wXSk6hpzsOwEb-2Q9s68o"))