import discord
from discord.ext import commands
import logging
from dotenv import load_dotenv
import json
import os
import string
from random import choice
import re

class PollView(discord.ui.View):
    def __init__(self, poll_id: int, title: str, question: str, options: list[str]):
        super().__init__(timeout=None)
        self.poll_id = poll_id
        self.title = title
        self.question = question
        self.options = options
        self.votes = {option: 0 for option in options}
        self.voters = {}

        for option in options:
            self.add_item(PollButton(option, self))

class PollButton(discord.ui.Button):
    def __init__(self, option: str, view: PollView):
        super().__init__(label=option, style=discord.ButtonStyle.primary)
        self.option = option
        self.poll_view = view

    async def callback(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        previous_vote = self.poll_view.voters.get(user_id)

        if previous_vote:
            self.poll_view.votes[previous_vote] -= 1

        self.poll_view.voters[user_id] = self.option
        self.poll_view.votes[self.option] += 1
        
        save_polls()

        await interaction.response.send_message(
            f"You voted for {self.option}", ephemeral=True
        )

def save_swear():
    with open(swear_file_path, "w", encoding="utf-8") as f:
        json.dump(swear_counts, f, ensure_ascii=False, indent=4)

def add_swear(user_id: int, original: str = None):
    user_id = str(user_id)
    if user_id not in swear_counts:
        swear_counts[user_id] = {}
    swear_counts[user_id][original] = swear_counts[user_id].get(original, 0) + 1
    save_swear()

def normalize_segment(seg: str):
    seg = seg.lower()
    seg = re.sub(r"(.)\1{2,}", r"\1\1", seg)
    seg = seg.translate(str.maketrans("", "", string.punctuation))
    return seg

def normalize_swear_list(swear_list):
    return [normalize_segment(word) for word in swear_list]

def load_swear_list(path):
    
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
        original_swears = [word.strip() for word in content.split(",") if word.strip() and word.strip() != "{}"]
        
    swears = [normalize_segment(word) for word in original_swears]
    return original_swears, swears
        
def is_swear(seg: str, swear: str) -> bool:
    seg == swear.lower()
    
def save_polls():
    data = {}
    for poll in polls.values():
        data[poll.title] = {
            "question" : poll.question,
            "options" : poll.options,
            "votes" : poll.votes,
            "voters" : {str(uid): opt for uid, opt in poll.voters.items()}
        }
    with open(poll_file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
        
def load_polls():
    if not os.path.exists(poll_file_path):
        return {}
    with open(poll_file_path, "r") as f:
        data = json.load(f)
    restored = {}
    for i, (title, polldata) in enumerate(data.items(), 1):
        view = PollView(i, title, polldata["question"], polldata["options"])
        view.votes = polldata["votes"]
        view.voters = {int(uid): opt for uid, opt in polldata["voters"].items()}
        restored[i] = view
    return restored

load_dotenv()
token = os.getenv('DISCORD_TOKEN')

handler = logging.FileHandler(filename='discord.log', encoding='utf-8', mode='w')
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
swear_list_path = "swearlist.txt"
slur_list_path = "slurlist.txt"
swear_file_path = "swear_count.json"
poll_file_path = "polls.json"
polls = {}
server_roles = ["D&D"]

with open(slur_list_path, "r", encoding="utf-8") as f:
    slurs = [line.strip().strip(",") for line in f if line.strip()]
    
if os.path.exists(swear_list_path):
    with open(swear_list_path, "r", encoding="utf-8") as f:
        content = f.read()
        original_swears = [word.strip() for word in content.split(",") if isinstance(word, str) 
                           and word.strip() and word.strip() != "{}"]
else:
    original_swears = []
    
swear_map = {normalize_segment(str(word)): str(word) for word in original_swears}

if os.path.exists(swear_file_path):
    with open(swear_file_path, "r", encoding="utf-8") as f:
        swear_counts = json.load(f)
else:
    swear_counts = {}

bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print("Ekki Ekki Ekki Pikang!")
    
@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    
    msg = message.content.lower()
    segment_msg = msg.split()
    normalized_segments = [normalize_segment(seg) for seg in segment_msg]
    
    for seg in normalized_segments:
        if seg in swear_map:
            original = swear_map[seg]         
            add_swear(message.author.id, original)
            counter = swear_counts[str(message.author.id)][original]
            if counter > 5:
                await message.delete()
            await message.channel.send(f":shield: :knife:")
        
    for slur in slurs:
        if slur in msg:
            await message.delete()
    
    await bot.process_commands(message)
    
@bot.command()
async def swearscore(ctx, member: discord.Member = None):
    member = member or ctx.author
    swearcount = swear_counts.get(str(member.id), {})
    if not swearcount:
        await ctx.send(f"{member.display_name} - You have no swears... yet")
        return
    await ctx.send(f"Swearscores for {member.display_name}:")
    for swear, count in swearcount.items():
        await ctx.send(f"``{swear}``:``{count}``")
        
@bot.command()
async def swearscoreuser(ctx, *, name: str = None):
    if not name:
        member = ctx.author
    else:
        member = discord.utils.find(
            lambda m: name.lower() in m.display_name.lower(),
            ctx.guild.members
        )
    if not member:
        await ctx.send(f"Could not find a member with display name containing: {name}")
        return
    swearcount = swear_counts.get(str(member.id), {})
    if not swearcount:
        await ctx.send(f"{member.display_name} - you have no swears... yet")
        return
    await ctx.send(f"``{member.display_name}:``")
    for swear, count in swearcount.items():
        await ctx.send(f"``{swear}``:``{count}``")
        
@bot.command()
async def allswearscores(ctx):
    if not swear_counts:
        await ctx.send("Nobody has sworen yet")
        return
    
    for member_id, swears in swear_counts.items():
        member = ctx.guild.get_member(int(member_id))
        name = member.display_name if member else f"User ({member_id})"
        
        await ctx.send(f"``{name}``")
        for swear, count in swears.items():
            await ctx.send(f"``{swear}``:``{count}``")

@bot.command()
async def assign(ctx, *, role=""):
    assigned_role = None
    if role == "d&d":
        assigned_role = discord.utils.get(ctx.guild.roles, name=server_roles[0])
    if assigned_role:
        result = server_roles[0]
        await ctx.author.add_roles(assigned_role)
        await ctx.send(f"{result} assigned to {ctx.author.mention}")
    else:
        await ctx.send("role invalid, please select a valid one")

@bot.command()
async def remove(ctx, *, role=""):
    remove_role = None
    if role == "d&d":
        remove_role = discord.utils.get(ctx.guild.roles, name=server_roles[0])
    if role:
        result = server_roles[0]
        await ctx.author.remove_roles(remove_role)
        await ctx.send(f"{result} removed from {ctx.author.mention}")
    else:
        await ctx.send("role invalid, please select a role assigned to you")

@bot.command()
async def makepoll(ctx, title: str, question: str, *options: str):
    if len(options) < 2:
        await ctx.send("Need two or more options!")
        return 

    poll_id = len(polls) + 1
    view = PollView(poll_id, title, question, list(options))
    polls[poll_id] = view

    embed = discord.Embed(title=title, description=question, color=discord.Color.orange())
    for i, option in enumerate(options, 1):
        embed.add_field(name=f"Option {i}", value=option, inline=False)

    await ctx.send(embed=embed, view=view)


@bot.command()
async def pollresult(ctx, *, search: str):
    
    if not os.path.exists(poll_file_path):
        await ctx.send("No polls exist yet")
        return
    
    with open(poll_file_path, "r") as f:
        data = json.load(f)
        
    found_poll = None
    for title, polldata in data.items():
        if search.lower() in title.lower():
            found_poll = (title, polldata)
            break
    
    if not found_poll:
        await ctx.send("Poll not found")
        return
    
    title, polldata = found_poll
    options = polldata["options"]
    if isinstance(options, str):
        options = [opt.strip() for opt in options.split(",")]
    
    embed = discord.Embed(title=f"Results for {title}", description=polldata["question"], color=discord.Color.orange())
    
    grouping = {option: [] for option in options}
    for user_id, option in polldata["voters"].items():
        member = ctx.guild.get_member(int(user_id))
        if member:
            display_name = member.display_name
        else:
            try:
                user = await bot.fetch_user(int(user_id))
                display_name = user.name
            except Exception:
                display_name = f"User not known"
        grouping.setdefault(option, []).append(display_name)
                
    for option in options:
        count = polldata["votes"].get(option, 0)
        voters = grouping.get(option, [])
        if voters:
            voter_list = ", ".join(voters)
            value = f"Votes: {count}\n{voter_list}"
        else:
            value = f"Votes: {count}\nNo Votes"
        embed.add_field(name=option, value=value, inline=False)
    await ctx.send(embed=embed)
    
bot.run(token, log_handler=handler, log_level=logging.DEBUG)