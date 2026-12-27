import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from roles import deal_roles, private_role_briefing
from room_store import Player, Room, RoomStore, validate_player_count

logger = logging.getLogger(__name__)

HELP_TEXT = (
    "Create and manage a game in a private chat with this bot:\n"
    "/newgame - choose a player count and create a room\n"
    "/newgame <5-20> - create a room directly\n"
    "/room - show room status and join link\n"
    "/players - list players\n"
    "/add <user ID> - add a player by numeric Telegram user ID\n"
    "/remove <user ID> - remove a player by numeric Telegram user ID\n"
    "/setcount <5-20> - change the room size\n"
    "/startgame - privately deal roles when the room is full\n"
    "/restart - reset the game and keep the roster\n"
    "/closegame - delete the room and its roster\n\n"
    "Use the buttons below the room link for common host actions. "
    "Players must open the shared link and press Start before roles can be sent."
)


def host_control_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Room status", callback_data="host:room"),
                InlineKeyboardButton("Players", callback_data="host:players"),
            ],
            [
                InlineKeyboardButton("Start game", callback_data="host:startgame"),
                InlineKeyboardButton("Restart", callback_data="host:restart"),
            ],
            [InlineKeyboardButton("Set player count", callback_data="host:setcount")],
            [InlineKeyboardButton("Close room", callback_data="host:close")],
        ]
    )


def room_info_text(room: Room, bot_username: str) -> str:
    status = "started" if room.status == "started" else "waiting for players"
    link = f"https://t.me/{bot_username}?start=join_{room.token}"
    return (
        f"Room: {len(room.players)}/{room.player_limit} players ({status}).\n"
        f"Join link:\n{link}"
    )


def command_user_id(update: Update) -> int | None:
    user = update.effective_user
    return user.id if user else None


async def get_managed_room(
    update: Update, store: RoomStore
) -> tuple[Room | None, bool]:
    chat = update.effective_chat
    message = update.effective_message
    if chat is None or message is None or chat.type != "private":
        if message:
            await message.reply_text("Manage rooms in a private chat with this bot.")
        return None, False

    room = store.get_room(chat.id)
    if room is None:
        await message.reply_text(
            "There is no room in this private chat. Create one with /newgame."
        )
        return None, False
    if command_user_id(update) != room.host_id:
        await message.reply_text("Only the person who created this room can manage it.")
        return None, False
    return room, True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return
    if context.args and context.args[0].startswith("join_"):
        chat = update.effective_chat
        if chat is None or chat.type != "private":
            await message.reply_text(
                "Open the room's join link in a private chat with this bot."
            )
            return
        token = context.args[0][5:]
        room = context.application.bot_data["room_store"].get_room_by_token(token)
        if room is None:
            await message.reply_text(
                "That room link is invalid or the room has been closed."
            )
            return
        try:
            added = context.application.bot_data["room_store"].add_player(
                room.chat_id,
                Player(user_id=user.id, name=user.full_name, username=user.username),
            )
        except ValueError as error:
            await message.reply_text(str(error))
            return
        await message.reply_text(
            "You joined the game. The host will deal your role when the room is full."
            if added
            else "You are already in this room."
        )
        return
    await message.reply_text(
        "Open the room's invite link to join. Use /help for instructions."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    if update.effective_message:
        await update.effective_message.reply_text(HELP_TEXT)


async def send_room_invite(
    update: Update, context: ContextTypes.DEFAULT_TYPE, player_limit: int
) -> bool:
    message = update.effective_message
    chat = update.effective_chat
    user_id = command_user_id(update)
    if message is None or chat is None or chat.type != "private" or user_id is None:
        if message:
            await message.reply_text("Create a room in a private chat with this bot.")
        return False
    try:
        validate_player_count(player_limit)
    except ValueError as error:
        await message.reply_text(
            str(error) or "Player count must be a number between 5 and 20."
        )
        return False

    bot_user = await context.bot.get_me()
    if not bot_user.username:
        await message.reply_text(
            "This bot has no username, so it cannot create a join link."
        )
        return False
    try:
        room = context.application.bot_data["room_store"].create_room(
            chat_id=chat.id, host_id=user_id, player_limit=player_limit
        )
    except ValueError as error:
        await message.reply_text(str(error))
        return False
    link = f"https://t.me/{bot_user.username}?start=join_{room.token}"
    await message.reply_text(
        f"Room created for {player_limit} players. Share this link with everyone:\n{link}",
        reply_markup=host_control_keyboard(),
    )
    return True


async def new_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is None:
        return
    if context.args:
        if len(context.args) != 1:
            await message.reply_text("Usage: /newgame [5-20]")
            return
        try:
            player_limit = int(context.args[0])
        except ValueError:
            await message.reply_text("Player count must be a number between 5 and 20.")
            return
        await send_room_invite(update, context, player_limit)
        return

    user_id = command_user_id(update)
    chat = update.effective_chat
    if user_id is None or chat is None or chat.type != "private":
        await message.reply_text("Create a room in a private chat with this bot.")
        return
    buttons = [
        InlineKeyboardButton(str(count), callback_data=f"newgame:{count}:{user_id}")
        for count in range(5, 21)
    ]
    keyboard = [buttons[index : index + 4] for index in range(0, len(buttons), 4)]
    await message.reply_text(
        "Choose the total number of players:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def choose_player_count(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if query is None or query.data is None:
        return
    _, count_text, host_id_text = query.data.split(":")
    if str(query.from_user.id) != host_id_text:
        await query.answer(
            "Only the person who opened this menu can choose.", show_alert=True
        )
        return
    await query.answer()
    created = await send_room_invite(update, context, int(count_text))
    if created:
        await query.edit_message_reply_markup(reply_markup=None)


async def room_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    bot_user = await context.bot.get_me()
    if not bot_user.username:
        await update.effective_message.reply_text("This bot has no username.")
        return
    await update.effective_message.reply_text(
        room_info_text(room, bot_user.username),
        reply_markup=host_control_keyboard(),
    )


async def list_players(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    if not room.players:
        await update.effective_message.reply_text("No players have joined yet.")
        return
    roster = "\n".join(
        f"{index}. {player.display_name} (ID: {player.user_id})"
        for index, player in enumerate(room.players, start=1)
    )
    await update.effective_message.reply_text(
        f"Players ({len(room.players)}/{room.player_limit}):\n{roster}"
    )


def player_from_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> Player | None:
    if len(context.args) == 1:
        try:
            user_id = int(context.args[0])
        except ValueError:
            return None
        return Player(user_id=user_id, name=f"User {user_id}", username=None)
    return None


async def add_player(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    player = player_from_command(update, context)
    if player is None:
        await update.effective_message.reply_text(
            "Usage: /add <numeric Telegram user ID>"
        )
        return
    try:
        added = context.application.bot_data["room_store"].add_player(
            room.chat_id, player
        )
    except ValueError as error:
        await update.effective_message.reply_text(str(error))
        return
    await update.effective_message.reply_text(
        f"Added {player.display_name}."
        if added
        else "That player is already in the room."
    )


async def remove_player(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    player = player_from_command(update, context)
    if player is None:
        await update.effective_message.reply_text(
            "Usage: /remove <numeric Telegram user ID>"
        )
        return
    try:
        removed = context.application.bot_data["room_store"].remove_player(
            room.chat_id, player.user_id
        )
    except ValueError as error:
        await update.effective_message.reply_text(str(error))
        return
    await update.effective_message.reply_text(
        f"Removed {player.display_name}."
        if removed
        else "That player is not in the room."
    )


async def set_count(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    if len(context.args) != 1:
        await update.effective_message.reply_text("Usage: /setcount <5-20>")
        return
    try:
        count = int(context.args[0])
        context.application.bot_data["room_store"].set_player_limit(room.chat_id, count)
    except ValueError as error:
        await update.effective_message.reply_text(
            str(error) or "Player count must be a number between 5 and 20."
        )
        return
    await update.effective_message.reply_text(f"Room size set to {count} players.")


async def start_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    if room.status == "started":
        await update.effective_message.reply_text(
            "The game is already started. Use /restart first."
        )
        return
    if len(room.players) != room.player_limit:
        await update.effective_message.reply_text(
            f"The room needs {room.player_limit} players; it currently has {len(room.players)}."
        )
        return

    try:
        room = context.application.bot_data["room_store"].start_game(room.chat_id)
    except ValueError as error:
        await update.effective_message.reply_text(str(error))
        return
    roles = deal_roles(room.player_limit)
    failed_players = []
    player_names = [
        f"{player.display_name} (ID: {player.user_id})" for player in room.players
    ]
    for player_index, player in enumerate(room.players):
        try:
            await context.bot.send_message(
                chat_id=player.user_id,
                text=private_role_briefing(roles, player_names, player_index),
            )
        except TelegramError:
            logger.warning("Unable to send a role to Telegram user %s", player.user_id)
            failed_players.append(player.display_name)

    if failed_players:
        await update.effective_message.reply_text(
            "Could not deliver roles to "
            + ", ".join(failed_players)
            + ". Some roles may already have been sent; ask everyone to ignore them, "
            "fix the player's access to the bot, then use /restart and deal again."
        )
        return
    await update.effective_message.reply_text(
        "Roles were sent privately. The game is ready to play offline."
    )


async def restart_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    restarted = context.application.bot_data["room_store"].restart_game(room.chat_id)
    await update.effective_message.reply_text(
        f"Game reset. The roster is unchanged ({len(restarted.players)}/{restarted.player_limit})."
    )


async def close_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    context.application.bot_data["room_store"].close_room(room.chat_id)
    await update.effective_message.reply_text("Room closed and roster deleted.")


async def host_controls(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None or query.data is None:
        return
    action = query.data.removeprefix("host:")
    is_setcount_action = (
        action == "setcount"
        or action == "setcount:cancel"
        or action.startswith("setcount:")
    )
    if (
        action
        not in {
            "room",
            "players",
            "startgame",
            "restart",
            "close",
            "close:confirm",
            "close:cancel",
        }
        and not is_setcount_action
    ):
        await query.answer("This button is no longer valid.", show_alert=True)
        return
    await query.answer()

    if action.startswith("close"):
        room, allowed = await get_managed_room(
            update, context.application.bot_data["room_store"]
        )
        if not allowed or room is None:
            return
        if action == "close":
            await query.edit_message_text(
                "Close this room and delete its roster?",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton(
                                "Close room", callback_data="host:close:confirm"
                            ),
                            InlineKeyboardButton(
                                "Cancel", callback_data="host:close:cancel"
                            ),
                        ]
                    ]
                ),
            )
        elif action == "close:confirm":
            context.application.bot_data["room_store"].close_room(room.chat_id)
            await query.edit_message_text("Room closed and roster deleted.")
        else:
            bot_user = await context.bot.get_me()
            text = (
                room_info_text(room, bot_user.username)
                if bot_user.username
                else "Room is still open. Use /room to show its join link."
            )
            await query.edit_message_text(
                f"{text}\n\nRoom controls:",
                reply_markup=host_control_keyboard(),
            )
        return

    if is_setcount_action:
        room, allowed = await get_managed_room(
            update, context.application.bot_data["room_store"]
        )
        if not allowed or room is None:
            return
        if action == "setcount":
            buttons = [
                InlineKeyboardButton(str(count), callback_data=f"host:setcount:{count}")
                for count in range(5, 21)
            ]
            keyboard = [
                buttons[index : index + 4] for index in range(0, len(buttons), 4)
            ]
            keyboard.append(
                [InlineKeyboardButton("Cancel", callback_data="host:setcount:cancel")]
            )
            await query.edit_message_text(
                "Choose the total number of players:",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        elif action == "setcount:cancel":
            bot_user = await context.bot.get_me()
            text = (
                room_info_text(room, bot_user.username)
                if bot_user.username
                else "Room controls restored. Use /room to show its join link."
            )
            await query.edit_message_text(
                f"{text}\n\nRoom controls:",
                reply_markup=host_control_keyboard(),
            )
        else:
            count_text = action.removeprefix("setcount:")
            if not count_text.isdecimal():
                await query.edit_message_text(
                    "Invalid player count.", reply_markup=host_control_keyboard()
                )
                return
            try:
                count = int(count_text)
                context.application.bot_data["room_store"].set_player_limit(
                    room.chat_id, count
                )
            except ValueError as error:
                await query.edit_message_text(
                    str(error), reply_markup=host_control_keyboard()
                )
                return
            await query.edit_message_text(
                f"Room size set to {count} players.\n\nRoom controls:",
                reply_markup=host_control_keyboard(),
            )
        return

    handlers = {
        "room": room_info,
        "players": list_players,
        "startgame": start_game,
        "restart": restart_game,
    }
    await handlers[action](update, context)


async def set_commands(application: Application) -> None:
    await application.bot.set_my_commands(
        [
            BotCommand("newgame", "Open the player-count menu"),
            BotCommand("room", "Show room status and join link"),
            BotCommand("players", "List room players"),
            BotCommand("add", "Add a player by numeric user ID"),
            BotCommand("remove", "Remove a player by numeric user ID"),
            BotCommand("setcount", "Change room size"),
            BotCommand("startgame", "Deal roles privately"),
            BotCommand("restart", "Reset game, keeping players"),
            BotCommand("closegame", "Delete room and roster"),
            BotCommand("help", "Show bot instructions"),
        ]
    )


def create_application(token: str, database_path: str | Path) -> Application:
    application = ApplicationBuilder().token(token).post_init(set_commands).build()
    application.bot_data["room_store"] = RoomStore(database_path)
    application.add_handler(
        CallbackQueryHandler(choose_player_count, pattern=r"^newgame:\d+:\d+$")
    )
    application.add_handler(CallbackQueryHandler(host_controls, pattern=r"^host:"))
    for command, handler in (
        ("start", start),
        ("newgame", new_game),
        ("room", room_info),
        ("players", list_players),
        ("add", add_player),
        ("remove", remove_player),
        ("setcount", set_count),
        ("startgame", start_game),
        ("restart", restart_game),
        ("closegame", close_game),
        ("help", help_command),
    ):
        application.add_handler(CommandHandler(command, handler))
    return application


def main() -> None:
    load_dotenv()
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in the environment or .env file.")
    database_path = os.getenv("DATABASE_PATH", str(Path("data") / "teambot.sqlite3"))
    create_application(token, database_path).run_polling()


if __name__ == "__main__":
    main()
