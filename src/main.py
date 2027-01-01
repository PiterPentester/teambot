import logging
import os
import secrets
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

from roles import deal_roles, party_ticket, private_role_briefing
from room_store import Player, Room, RoomStore, validate_player_count

logger = logging.getLogger(__name__)

HELP_TEXT = (
    "Створюйте та керуйте гру в приватному чаті з цим ботом:\n"
    "/newgame — обрати кількість гравців і створити кімнату\n"
    "/newgame <5-20> — одразу створити кімнату\n"
    "/room — показати стан кімнати та посилання для приєднання\n"
    "/players — показати список гравців\n"
    "/add <ID користувача> — додати гравця за числовим ID у Telegram\n"
    "/remove <ID користувача> — видалити гравця за числовим ID у Telegram\n"
    "/setcount <5-20> — змінити розмір кімнати\n"
    "/startgame — таємно роздати ролі, коли кімната заповнена\n"
    "/restart — скинути гру, зберігши склад\n"
    "/closegame — видалити кімнату та її склад\n\n"
    "У повідомленні з роллю натисніть «Сховати роль», щоб залишити видимим лише партійний квиток. "
    "Натисніть «Показати роль», щоб побачити деталі знову.\n\n"
    "Для звичайних діях ведучого використовуйте кнопки під посиланням на кімнату. "
    "Гравці мають відкрити спільне посилання й натиснути «Старт», перш ніж можна буде надсилати ролі."
)


def host_control_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Стан кімнати", callback_data="host:room"),
                InlineKeyboardButton("Гравці", callback_data="host:players"),
            ],
            [
                InlineKeyboardButton("Розпочати гру", callback_data="host:startgame"),
                InlineKeyboardButton("Перезапуск", callback_data="host:restart"),
            ],
            [
                InlineKeyboardButton(
                    "Змінити кількість гравців", callback_data="host:setcount"
                )
            ],
            [InlineKeyboardButton("Закрити кімнату", callback_data="host:close")],
        ]
    )


def role_visibility_keyboard(
    chat_id: int,
    recipient_id: int,
    role_player_id: int,
    game_id: str,
    revealed: bool,
) -> InlineKeyboardMarkup:
    action = "hide" if revealed else "show"
    label = "Сховати роль" if revealed else "Показати роль"
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    label,
                    callback_data=(
                        f"role:{action}:{chat_id}:{recipient_id}:"
                        f"{role_player_id}:{game_id}"
                    ),
                )
            ]
        ]
    )


def room_info_text(room: Room, bot_username: str) -> str:
    status = "гра розпочалася" if room.status == "started" else "очікування гравців"
    link = f"https://t.me/{bot_username}?start=join_{room.token}"
    return (
        f"Кімната: {len(room.players)}/{room.player_limit} гравців ({status}).\n"
        f"Посилання для приєднання:\n{link}"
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
            await message.reply_text("Керуйте кімнатами в приватному чаті з цим ботом.")
        return None, False

    room = store.get_room(chat.id)
    if room is None:
        await message.reply_text(
            "У цьому приватному чаті немає кімнати. Створіть її командою /newgame."
        )
        return None, False
    if command_user_id(update) != room.host_id:
        await message.reply_text("Керувати кімнатою може лише той, хто її створив.")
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
                "Відкрийте посилання на кімнату в приватному чаті з цим ботом."
            )
            return
        token = context.args[0][5:]
        room = context.application.bot_data["room_store"].get_room_by_token(token)
        if room is None:
            await message.reply_text("Це посилання недійсне або кімнату вже закрито.")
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
            "Ви приєдналися до гри. Ведучий надішле вам роль, коли кімната заповниться."
            if added
            else "Ви вже перебуваєте в цій кімнаті."
        )
        return
    await message.reply_text(
        "Відкрийте запрошення до кімнати, щоб приєднатися. Для інструкцій використайте /help."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        help_text = HELP_TEXT
        if context.application.bot_data.get("demo"):
            help_text += "\nDEMO-режим увімкнено: /newgame створює тестову гру."
        await update.effective_message.reply_text(help_text)


async def send_room_invite(
    update: Update, context: ContextTypes.DEFAULT_TYPE, player_limit: int
) -> bool:
    message = update.effective_message
    chat = update.effective_chat
    user_id = command_user_id(update)
    if message is None or chat is None or chat.type != "private" or user_id is None:
        if message:
            await message.reply_text("Створіть кімнату в приватному чаті з цим ботом.")
        return False
    try:
        validate_player_count(player_limit)
    except ValueError as error:
        await message.reply_text(
            str(error) or "Кількість гравців має бути числом від 5 до 20."
        )
        return False

    bot_user = await context.bot.get_me()
    if not bot_user.username:
        await message.reply_text(
            "У цього бота немає імені користувача, тому створити посилання неможливо."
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
        f"Кімнату для {player_limit} гравців створено. Поділіться цим посиланням:\n{link}",
        reply_markup=host_control_keyboard(),
    )
    return True


async def new_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is None:
        return
    if context.application.bot_data.get("demo"):
        await demo_game(update, context)
        return
    if context.args:
        if len(context.args) != 1:
            await message.reply_text("Використання: /newgame [5-20]")
            return
        try:
            player_limit = int(context.args[0])
        except ValueError:
            await message.reply_text("Кількість гравців має бути числом від 5 до 20.")
            return
        await send_room_invite(update, context, player_limit)
        return

    user_id = command_user_id(update)
    chat = update.effective_chat
    if user_id is None or chat is None or chat.type != "private":
        await message.reply_text("Створіть кімнату в приватному чаті з цим ботом.")
        return
    buttons = [
        InlineKeyboardButton(str(count), callback_data=f"newgame:{count}:{user_id}")
        for count in range(5, 21)
    ]
    keyboard = [buttons[index : index + 4] for index in range(0, len(buttons), 4)]
    await message.reply_text(
        "Оберіть загальну кількість гравців:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def demo_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    user_id = command_user_id(update)
    if message is None or chat is None or chat.type != "private" or user_id is None:
        if message:
            await message.reply_text("Створіть тестову гру в приватному чаті з ботом.")
        return

    if context.args:
        if len(context.args) != 1:
            await message.reply_text("Використання: /newgame [5-20]")
            return
        try:
            player_limit = int(context.args[0])
        except ValueError:
            await message.reply_text("Кількість гравців має бути числом від 5 до 20.")
            return
    else:
        player_limit = 5

    try:
        validate_player_count(player_limit)
        room = context.application.bot_data["room_store"].create_test_room(
            chat_id=chat.id,
            host_id=user_id,
            player_limit=player_limit,
        )
    except ValueError as error:
        await message.reply_text(str(error))
        return

    await message.reply_text(
        f"Тестову гру на {player_limit} гравців створено. "
        f"Кімната вже заповнена тестовими гравцями: {len(room.players)}/{room.player_limit}. "
        "Виконайте /startgame.",
        reply_markup=host_control_keyboard(),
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
            "Лише той, хто відкрив це меню, може обрати.", show_alert=True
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
        await update.effective_message.reply_text(
            "У цього бота немає імені користувача."
        )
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
        await update.effective_message.reply_text("Ще жодного гравця не приєдналось.")
        return
    roster = "\n".join(
        f"{index}. {player.display_name} (ID: {player.user_id})"
        for index, player in enumerate(room.players, start=1)
    )
    await update.effective_message.reply_text(
        f"Гравці ({len(room.players)}/{room.player_limit}):\n{roster}"
    )


def player_from_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> Player | None:
    if len(context.args) == 1:
        try:
            user_id = int(context.args[0])
        except ValueError:
            return None
        return Player(user_id=user_id, name=f"Користувач {user_id}", username=None)
    return None


async def cleanup_role_messages(
    chat_id: int, context: ContextTypes.DEFAULT_TYPE, store: RoomStore
) -> int:
    failed_count = 0
    for recipient_chat_id, message_id in store.get_role_messages(chat_id):
        try:
            await context.bot.delete_message(
                chat_id=recipient_chat_id,
                message_id=message_id,
            )
        except TelegramError as error:
            logger.warning(
                "Не вдалося видалити повідомлення з роллю %s у чаті %s: %s",
                message_id,
                recipient_chat_id,
                error,
            )
            failed_count += 1
        else:
            store.remove_role_message(chat_id, recipient_chat_id, message_id)
    return failed_count


def cleanup_warning(failed_count: int) -> str:
    if failed_count == 0:
        return ""
    return (
        f" Не вдалося автоматично видалити повідомлень із ролями: {failed_count}. "
        "Перевірте їх вручну."
    )


async def add_player(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    player = player_from_command(update, context)
    if player is None:
        await update.effective_message.reply_text(
            "Використання: /add <числовий ID користувача Telegram>"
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
        f"Додано {player.display_name}." if added else "Цей гравець уже в кімнаті."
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
            "Використання: /remove <числовий ID користувача Telegram>"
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
        f"Видалено {player.display_name}."
        if removed
        else "Цього гравця немає в кімнаті."
    )


async def set_count(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    if len(context.args) != 1:
        await update.effective_message.reply_text("Використання: /setcount <5-20>")
        return
    try:
        count = int(context.args[0])
        context.application.bot_data["room_store"].set_player_limit(room.chat_id, count)
    except ValueError as error:
        await update.effective_message.reply_text(
            str(error) or "Кількість гравців має бути числом від 5 до 20."
        )
        return
    await update.effective_message.reply_text(
        f"Розмір кімнати встановлено: {count} гравців."
    )


async def start_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    if room.status == "started":
        await update.effective_message.reply_text(
            "Гра вже розпочалася. Спочатку використайте /restart."
        )
        return
    if len(room.players) != room.player_limit:
        await update.effective_message.reply_text(
            f"Кімнаті потрібно {room.player_limit} гравців; зараз у ній {len(room.players)}."
        )
        return

    try:
        room = context.application.bot_data["room_store"].start_game(room.chat_id)
    except ValueError as error:
        await update.effective_message.reply_text(str(error))
        return
    roles = deal_roles(room.player_limit)
    player_names = [
        f"{player.display_name} (ID: {player.user_id})" for player in room.players
    ]
    briefings = [
        private_role_briefing(roles, player_names, player_index)
        for player_index in range(room.player_limit)
    ]
    game_id = secrets.token_urlsafe(8)
    store = context.application.bot_data["room_store"]
    store.set_role_assignments(
        room.chat_id,
        game_id,
        [
            (player.user_id, role, briefing)
            for player, role, briefing in zip(room.players, roles, briefings)
        ],
    )
    failed_players = []
    is_test_game = any(player.user_id < 0 for player in room.players)
    for player_index, player in enumerate(room.players):
        if player.user_id < 0:
            try:
                sent_message = await context.bot.send_message(
                    chat_id=room.host_id,
                    text=(
                        f"Тестовий гравець «{player.display_name}»:\n"
                        f"{briefings[player_index]}\n\n"
                        f"{party_ticket(roles[player_index])}"
                    ),
                    reply_markup=role_visibility_keyboard(
                        room.chat_id,
                        room.host_id,
                        player.user_id,
                        game_id,
                        revealed=True,
                    ),
                )
                store.add_role_message(
                    room.chat_id, room.host_id, sent_message.message_id
                )
            except TelegramError:
                logger.warning(
                    "Не вдалося надіслати тестову роль ведучому для %s",
                    player.display_name,
                )
                failed_players.append(player.display_name)
            continue
        try:
            sent_message = await context.bot.send_message(
                chat_id=player.user_id,
                text=f"{briefings[player_index]}\n\n{party_ticket(roles[player_index])}",
                reply_markup=role_visibility_keyboard(
                    room.chat_id,
                    player.user_id,
                    player.user_id,
                    game_id,
                    revealed=True,
                ),
            )
            store.add_role_message(
                room.chat_id, player.user_id, sent_message.message_id
            )
        except TelegramError:
            logger.warning(
                "Не вдалося надіслати роль користувачу Telegram %s", player.user_id
            )
            failed_players.append(player.display_name)

    if failed_players:
        if is_test_game:
            await update.effective_message.reply_text(
                "Не вдалося надіслати тестові ролі для "
                + ", ".join(failed_players)
                + ". Виконайте /restart, а потім /startgame, щоб повторити роздачу."
            )
        else:
            await update.effective_message.reply_text(
                "Не вдалося надіслати ролі: "
                + ", ".join(failed_players)
                + ". Деякі ролі могли вже бути надіслані; попросіть усіх проігнорувати їх, "
                "відновіть доступ гравця до бота, потім використайте /restart і роздайте ролі знову."
            )
        return
    await update.effective_message.reply_text(
        "Тестові ролі роздано. Кнопка під повідомленням приховує роль і залишає партійний квиток."
        if is_test_game
        else "Ролі надіслано приватно. У гру можна грати офлайн."
    )


async def toggle_role_visibility(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    chat = update.effective_chat
    if query is None or query.data is None:
        return
    (
        _,
        action,
        chat_id_text,
        recipient_id_text,
        role_player_id_text,
        game_id,
    ) = query.data.split(":")
    chat_id = int(chat_id_text)
    recipient_id = int(recipient_id_text)
    role_player_id = int(role_player_id_text)
    if (
        chat is None
        or chat.type != "private"
        or chat.id != recipient_id
        or query.from_user.id != recipient_id
    ):
        await query.answer("Ця кнопка не для вас.", show_alert=True)
        return
    store = context.application.bot_data["room_store"]
    role_label = ""
    if role_player_id < 0:
        room = store.get_room(chat_id)
        if (
            not context.application.bot_data.get("demo")
            or room is None
            or room.host_id != recipient_id
        ):
            await query.answer("Ця кнопка не для вас.", show_alert=True)
            return
        test_player = next(
            (player for player in room.players if player.user_id == role_player_id),
            None,
        )
        if test_player is None:
            await query.answer(
                "Дані ролі недоступні: гру перезапущено або завершено.",
                show_alert=True,
            )
            return
        role_label = f"Тестовий гравець «{test_player.display_name}»:\n"
    elif role_player_id != recipient_id:
        await query.answer("Ця кнопка не для вас.", show_alert=True)
        return
    details = store.get_role_details(chat_id, role_player_id, game_id)
    if details is None:
        await query.answer(
            "Дані ролі недоступні: гру перезапущено або завершено.", show_alert=True
        )
        return
    role, briefing = details
    await query.answer()
    revealed = action == "show"
    text = (
        f"{role_label}{briefing}\n\n{party_ticket(role)}"
        if revealed
        else party_ticket(role)
    )
    await query.edit_message_text(
        text=text,
        reply_markup=role_visibility_keyboard(
            chat_id, recipient_id, role_player_id, game_id, revealed
        ),
    )


async def restart_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    store = context.application.bot_data["room_store"]
    failed_count = await cleanup_role_messages(room.chat_id, context, store)
    restarted = store.restart_game(room.chat_id)
    await update.effective_message.reply_text(
        f"Гру скинуто. Склад не змінено "
        f"({len(restarted.players)}/{restarted.player_limit})."
        f"{cleanup_warning(failed_count)}"
    )


async def close_game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    room, allowed = await get_managed_room(
        update, context.application.bot_data["room_store"]
    )
    if not allowed or room is None:
        return
    store = context.application.bot_data["room_store"]
    failed_count = await cleanup_role_messages(room.chat_id, context, store)
    store.close_room(room.chat_id)
    await update.effective_message.reply_text(
        f"Кімнату закрито, склад видалено.{cleanup_warning(failed_count)}"
    )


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
        await query.answer("Ця кнопка вже недійсна.", show_alert=True)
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
                "Закрити цю кімнату та видалити її склад?",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton(
                                "Закрити кімнату", callback_data="host:close:confirm"
                            ),
                            InlineKeyboardButton(
                                "Скасувати", callback_data="host:close:cancel"
                            ),
                        ]
                    ]
                ),
            )
        elif action == "close:confirm":
            store = context.application.bot_data["room_store"]
            failed_count = await cleanup_role_messages(room.chat_id, context, store)
            store.close_room(room.chat_id)
            await query.edit_message_text(
                f"Кімнату закрито, склад видалено.{cleanup_warning(failed_count)}"
            )
        else:
            bot_user = await context.bot.get_me()
            text = (
                room_info_text(room, bot_user.username)
                if bot_user.username
                else "Кімната все ще відкрита. Використайте /room, щоб показати посилання."
            )
            await query.edit_message_text(
                f"{text}\n\nКерування кімнатою:",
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
                [
                    InlineKeyboardButton(
                        "Скасувати", callback_data="host:setcount:cancel"
                    )
                ]
            )
            await query.edit_message_text(
                "Оберіть загальну кількість гравців:",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        elif action == "setcount:cancel":
            bot_user = await context.bot.get_me()
            text = (
                room_info_text(room, bot_user.username)
                if bot_user.username
                else "Керування кімнатою відновлено. Використайте /room, щоб показати посилання."
            )
            await query.edit_message_text(
                f"{text}\n\nКерування кімнатою:",
                reply_markup=host_control_keyboard(),
            )
        else:
            count_text = action.removeprefix("setcount:")
            if not count_text.isdecimal():
                await query.edit_message_text(
                    "Неправильна кількість гравців.",
                    reply_markup=host_control_keyboard(),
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
                f"Розмір кімнати встановлено: {count} гравців.\n\nКерування кімнатою:",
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
    commands = [
        BotCommand("newgame", "Відкрити меню кількості гравців"),
        BotCommand("room", "Показати стан кімнати та посилання"),
        BotCommand("players", "Показати список гравців"),
        BotCommand("add", "Додати гравця за числовим ID"),
        BotCommand("remove", "Видалити гравця за числовим ID"),
        BotCommand("setcount", "Змінити розмір кімнати"),
        BotCommand("startgame", "Таємно роздати ролі"),
        BotCommand("restart", "Скинути гру, зберігши гравців"),
        BotCommand("closegame", "Видалити кімнату та склад"),
        BotCommand("help", "Показати інструкції"),
    ]
    await application.bot.set_my_commands(commands)


def create_application(
    token: str, database_path: str | Path, demo: bool = False
) -> Application:
    application = ApplicationBuilder().token(token).post_init(set_commands).build()
    application.bot_data["room_store"] = RoomStore(database_path)
    application.bot_data["demo"] = demo
    application.add_handler(
        CallbackQueryHandler(choose_player_count, pattern=r"^newgame:\d+:\d+$")
    )
    application.add_handler(CallbackQueryHandler(host_controls, pattern=r"^host:"))
    application.add_handler(
        CallbackQueryHandler(
            toggle_role_visibility,
            pattern=r"^role:(hide|show):-?\d+:\d+:-?\d+:[A-Za-z0-9_-]+$",
        )
    )
    command_handlers = (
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
    )
    for command, handler in command_handlers:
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
        raise RuntimeError(
            "Встановіть TELEGRAM_BOT_TOKEN у змінних середовища або у файлі .env."
        )
    database_path = os.getenv("DATABASE_PATH", str(Path("data") / "teambot.sqlite3"))
    demo = os.getenv("DEMO", "false").strip().lower() in {"1", "true", "yes", "on"}
    create_application(token, database_path, demo=demo).run_polling()


if __name__ == "__main__":
    main()
