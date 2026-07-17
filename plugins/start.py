from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from config import Config
from database.reaction_db import ReactionDB
from database.owner_db import OwnerDB
from plugins.auto_react import get_bot_id
from utils.markdown import escape_markdown

reaction_db = ReactionDB()
owner_db = OwnerDB()

START_TEXT = """👋 **Namaste {name}!**

Main ek **Auto Reaction Bot** hoon. Mujhe apne group/channel me admin bana kar add karo, main automatically har naye message par reaction laga dunga.

**Commands:**
/setreaction 👍❤️🔥 - reaction emojis set karo (space se alag)
/setdelay 5 - reaction delay seconds me set karo
/togglereact - reaction on/off karo is chat ke liye
/mysettings - current settings dekho
/clone - apna khud ka reaction bot banwane ke baare me jaano
/help - sab commands dekho
"""

HELP_TEXT_CHAT_ADMIN = """**📋 Commands List**

**Chat Admin Commands (group/channel me use karo):**
/setreaction <emojis> - Reaction emojis set karo. Example: `/setreaction 👍 ❤️ 🔥`
/setdelay <seconds> - Reaction se pehle wait time. Example: `/setdelay 3`
/togglereact - Reaction on/off toggle
/multireact on|off - Ek message par multiple emoji reaction bhejo
/mysettings - Is chat ki current settings dekho
/clone - apna khud ka reaction bot banwane ke baare me jaano
"""

HELP_TEXT_MASTER_OWNER = """
**Bot Owner Commands:**
/addclone <bot_token> - Naya clone bot banao
/listclones - Sab clones dekho
/removeclone <bot_id> - Clone delete karo
/clonestats <bot_id> - Clone ka stats dekho
/broadcast <message> - (reply karke) master + sab active clones ke users ko ek saath bhejo
/listowners - Sab owners dekho
"""

HELP_TEXT_SUPER_OWNER = """
**Super Owner Commands:**
/addowner <user_id> - Kisi ko bhi owner access do (bina redeploy)
/removeowner <user_id> - Kisi added owner ka access hatao
"""

CLONE_PROMO_TEXT = """🤖 **Want your own Reaction Bot?**

This bot is a clone — anyone can get their own personal reaction bot built just like this one, fully branded for their own group or channel.

To get your own bot made, contact: @{contact}
"""


async def _is_owner(uid: int | None) -> bool:
    if uid is None:
        return False
    if uid in Config.OWNER_IDS:
        return True
    return await owner_db.is_owner(uid)


def _home_keyboard(is_master: bool, is_owner_flag: bool) -> InlineKeyboardMarkup:
    """
    Master bot and clone bots serve different purposes, so their menus differ:
    - Every bot (master + clones) gets Help and Get Your Own Bot.
    - Only the master bot, and only for owners, gets the Owner Panel row -
      clone bots have no clone-management features to show here.
    """
    rows = [
        [
            InlineKeyboardButton("📋 Help", callback_data="menu_help"),
            InlineKeyboardButton("🎭 Get Your Own Bot", callback_data="menu_clone"),
        ]
    ]
    if is_master and is_owner_flag:
        rows.append([InlineKeyboardButton("👑 Owner Panel", callback_data="menu_owner")])
    return InlineKeyboardMarkup(rows)


def _back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="menu_home")]])


@Client.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    clone_id = get_bot_id(client)
    await reaction_db.add_user(clone_id, message.from_user.id)
    name = escape_markdown(message.from_user.first_name) or "Dost"
    is_master = not getattr(client, "is_clone", False)
    owner_flag = await _is_owner(message.from_user.id)
    await message.reply_text(
        START_TEXT.format(name=name),
        reply_markup=_home_keyboard(is_master, owner_flag),
    )


@Client.on_message(filters.command("help"))
async def help_cmd(client: Client, message: Message):
    text = HELP_TEXT_CHAT_ADMIN
    is_master = not getattr(client, "is_clone", False)
    uid = message.from_user.id if message.from_user else None

    if is_master and uid is not None:
        is_super_owner = uid in Config.OWNER_IDS
        if is_super_owner or await owner_db.is_owner(uid):
            text += HELP_TEXT_MASTER_OWNER
        if is_super_owner:
            text += HELP_TEXT_SUPER_OWNER

    await message.reply_text(text)


@Client.on_message(filters.command("clone"))
async def clone_promo_cmd(client: Client, message: Message):
    await message.reply_text(CLONE_PROMO_TEXT.format(contact=Config.CONTACT_USERNAME))


# ---------- Inline menu callbacks (buttons shown under /start) ----------
# These mirror /help, /clone and the owner-only help sections above exactly,
# just rendered as tappable buttons instead of separate commands. The
# original commands are untouched, so nothing about them changes.

@Client.on_callback_query(filters.regex("^menu_home$"))
async def cb_menu_home(client: Client, query: CallbackQuery):
    name = escape_markdown(query.from_user.first_name) or "Dost"
    is_master = not getattr(client, "is_clone", False)
    owner_flag = await _is_owner(query.from_user.id)
    await query.message.edit_text(
        START_TEXT.format(name=name),
        reply_markup=_home_keyboard(is_master, owner_flag),
    )
    await query.answer()


@Client.on_callback_query(filters.regex("^menu_help$"))
async def cb_menu_help(client: Client, query: CallbackQuery):
    text = HELP_TEXT_CHAT_ADMIN
    is_master = not getattr(client, "is_clone", False)
    uid = query.from_user.id

    if is_master:
        is_super_owner = uid in Config.OWNER_IDS
        if is_super_owner or await owner_db.is_owner(uid):
            text += HELP_TEXT_MASTER_OWNER
        if is_super_owner:
            text += HELP_TEXT_SUPER_OWNER

    await query.message.edit_text(text, reply_markup=_back_keyboard())
    await query.answer()


@Client.on_callback_query(filters.regex("^menu_clone$"))
async def cb_menu_clone(client: Client, query: CallbackQuery):
    text = CLONE_PROMO_TEXT.format(contact=Config.CONTACT_USERNAME)
    await query.message.edit_text(text, reply_markup=_back_keyboard())
    await query.answer()


@Client.on_callback_query(filters.regex("^menu_owner$"))
async def cb_menu_owner(client: Client, query: CallbackQuery):
    is_master = not getattr(client, "is_clone", False)
    uid = query.from_user.id
    owner_flag = await _is_owner(uid)

    if not (is_master and owner_flag):
        return await query.answer("❌ Ye sirf bot owners ke liye hai.", show_alert=True)

    text = "👑 **Owner Panel**\n\n" + HELP_TEXT_MASTER_OWNER
    if uid in Config.OWNER_IDS:
        text += HELP_TEXT_SUPER_OWNER
    await query.message.edit_text(text, reply_markup=_back_keyboard())
    await query.answer()
