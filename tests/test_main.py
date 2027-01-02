import asyncio
import sqlite3
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telegram.error import TelegramError

from main import (
    close_game,
    demo_game,
    host_controls,
    new_game,
    restart_game,
    send_room_invite,
    start_game,
    toggle_role_visibility,
)
from roles import (
    FASCIST,
    HITLER,
    LIBERAL,
    deal_roles,
    party_ticket,
    private_role_briefing,
)
from room_store import Player, RoomStore


def test_player_display_name_includes_name_username_and_id() -> None:
    assert (
        Player(user_id=123, name="Іван Петренко", username="ivan").display_name
        == "Іван Петренко (@ivan, ID: 123)"
    )
    assert (
        Player(user_id=456, name="Користувач 456", username=None).display_name
        == "Користувач 456 (ID: 456)"
    )


@pytest.mark.parametrize(
    ("player_count", "fascist_count"),
    [
        (5, 1),
        (6, 1),
        (7, 2),
        (8, 2),
        (9, 3),
        (10, 3),
        (11, 4),
        (12, 4),
        (13, 4),
        (14, 5),
        (15, 5),
        (16, 5),
        (17, 6),
        (18, 6),
        (19, 6),
        (20, 7),
    ],
)
def test_role_distribution(player_count: int, fascist_count: int) -> None:
    roles = deal_roles(player_count)

    assert len(roles) == player_count
    assert roles.count(HITLER) == 1
    assert roles.count(FASCIST) == fascist_count
    assert roles.count(LIBERAL) == player_count - fascist_count - 1


@pytest.mark.parametrize(
    ("role", "ticket"),
    [
        (LIBERAL, "Партійний квиток: Ліберал"),
        (FASCIST, "Партійний квиток: Фашист"),
        (HITLER, "Партійний квиток: Фашист"),
    ],
)
def test_party_ticket_only_shows_faction(role: str, ticket: str) -> None:
    assert party_ticket(role) == ticket


@pytest.mark.parametrize("player_count", [4, 21])
def test_role_deal_rejects_counts_outside_supported_range(player_count: int) -> None:
    with pytest.raises(ValueError, match="від 5 до 20"):
        deal_roles(player_count)


@pytest.mark.parametrize("player_count", [5, 6])
def test_fascist_and_hitler_know_their_teammates_in_small_games(
    player_count: int,
) -> None:
    roles = [FASCIST, HITLER, *([LIBERAL] * (player_count - 2))]
    names = [f"Player {index}" for index in range(player_count)]

    fascist_briefing = private_role_briefing(roles, names, 0)
    hitler_briefing = private_role_briefing(roles, names, 1)

    assert "Player 1 (Гітлер)" in fascist_briefing
    assert (
        "Ваша команда фашистів, включно з Гітлером:\n• Player 1 (Гітлер)."
        in fascist_briefing
    )
    assert "Ваші товариші-фашисти" in hitler_briefing
    assert "Player 0" in hitler_briefing
    assert "Ваші товариші-фашисти:\n• Player 0." in hitler_briefing


@pytest.mark.parametrize("player_count", [7, 10])
def test_fascists_know_hitler_but_hitler_does_not_know_fascists_in_large_games(
    player_count: int,
) -> None:
    roles = [FASCIST, FASCIST, HITLER, *([LIBERAL] * (player_count - 3))]
    names = [f"Player {index}" for index in range(player_count)]

    first_fascist = private_role_briefing(roles, names, 0)
    second_fascist = private_role_briefing(roles, names, 1)
    hitler = private_role_briefing(roles, names, 2)

    assert "Player 1" in first_fascist
    assert "Player 2 (Гітлер)" in first_fascist
    assert (
        "Ваша команда фашистів, включно з Гітлером:\n• Player 1\n• Player 2 (Гітлер)."
        in first_fascist
    )
    assert "Player 0" in second_fascist
    assert "Player 2" in second_fascist
    assert "не знаєте їхніх ідентичностей" in hitler
    assert "Player 0" not in hitler
    assert "Player 1" not in hitler


def test_room_lifecycle_and_database_persistence(tmp_path) -> None:
    database_path = tmp_path / "rooms.sqlite3"
    store = RoomStore(database_path)
    room = store.create_room(chat_id=-100, host_id=1, player_limit=6)
    players = [
        Player(user_id=user_id, name=f"Player {user_id}", username=None)
        for user_id in range(10, 16)
    ]

    assert store.add_player(room.chat_id, players[0])
    assert not store.add_player(room.chat_id, players[0])
    for player in players[1:5]:
        assert store.add_player(room.chat_id, player)
    with pytest.raises(ValueError, match="до заповнення кімнати"):
        store.start_game(room.chat_id)
    assert store.add_player(room.chat_id, players[5])
    with pytest.raises(ValueError, match="Спочатку видаліть гравців"):
        store.set_player_limit(room.chat_id, 5)

    started_room = store.start_game(room.chat_id)
    assert started_room.status == "started"
    game_id = "test-game"
    store.set_role_assignments(
        room.chat_id,
        game_id,
        [
            (players[0].user_id, HITLER, "Роль Гітлер"),
            (players[1].user_id, FASCIST, "Роль Фашист і команда"),
        ],
    )
    assert store.get_role_details(room.chat_id, players[0].user_id, game_id) == (
        HITLER,
        "Роль Гітлер",
    )
    assert store.get_role_details(room.chat_id, players[1].user_id, game_id) == (
        FASCIST,
        "Роль Фашист і команда",
    )
    assert store.get_role_details(room.chat_id, 999, game_id) is None
    assert store.get_role_details(room.chat_id, players[0].user_id, "old-game") is None
    store.add_role_message(room.chat_id, players[0].user_id, 101)
    store.add_role_message(room.chat_id, players[1].user_id, 102)
    assert store.get_role_messages(room.chat_id) == [
        (players[0].user_id, 101),
        (players[1].user_id, 102),
    ]
    with pytest.raises(ValueError, match="Гра вже розпочалася"):
        store.add_player(room.chat_id, Player(user_id=20, name="Extra", username=None))

    reopened_store = RoomStore(database_path)
    persisted = reopened_store.get_room_by_token(room.token)
    assert persisted is not None
    assert persisted.status == "started"
    assert len(persisted.players) == 6

    restarted = reopened_store.restart_game(room.chat_id)
    assert restarted.status == "open"
    assert (
        reopened_store.get_role_details(room.chat_id, players[0].user_id, game_id)
        is None
    )
    assert reopened_store.get_role_messages(room.chat_id) == [
        (players[0].user_id, 101),
        (players[1].user_id, 102),
    ]
    reopened_store.remove_role_message(room.chat_id, players[0].user_id, 101)
    assert reopened_store.get_role_messages(room.chat_id) == [(players[1].user_id, 102)]
    assert len(restarted.players) == 6
    assert reopened_store.remove_player(room.chat_id, players[0].user_id)
    assert reopened_store.close_room(room.chat_id)
    assert reopened_store.get_room(room.chat_id) is None
    assert reopened_store.get_role_messages(room.chat_id) == []


def test_role_assignment_schema_migrates_existing_database(tmp_path) -> None:
    database_path = tmp_path / "rooms.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE role_assignments (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                PRIMARY KEY (chat_id, user_id)
            )
            """
        )

    RoomStore(database_path)

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(role_assignments)")
        }
    assert {"briefing", "game_id"} <= columns


def test_room_size_is_limited_to_five_through_twenty(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")

    for count in (4, 21):
        with pytest.raises(ValueError, match="від 5 до 20"):
            store.create_room(chat_id=count, host_id=1, player_limit=count)


def test_create_test_room_fills_with_synthetic_players(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")

    room = store.create_test_room(chat_id=123, host_id=456, player_limit=6)

    assert len(room.players) == 6
    assert room.players[0].user_id == 456
    assert all(player.user_id < 0 for player in room.players[1:])


def test_demo_game_creates_private_test_room(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=456),
    )
    context = SimpleNamespace(
        args=["8"],
        application=SimpleNamespace(bot_data={"room_store": store}),
    )

    asyncio.run(demo_game(update, context))

    room = store.get_room(123)
    assert room is not None
    assert room.player_limit == 8
    assert len(room.players) == 8
    assert room.players[0].user_id == 456
    message.reply_text.assert_awaited_once()


def test_new_game_uses_demo_mode_when_enabled(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=456),
    )
    context = SimpleNamespace(
        args=["7"],
        application=SimpleNamespace(bot_data={"room_store": store, "demo": True}),
    )

    asyncio.run(new_game(update, context))

    room = store.get_room(123)
    assert room is not None
    assert room.player_limit == 7
    assert len(room.players) == 7


def test_role_message_can_hide_and_reveal_private_details(tmp_path) -> None:
    user_id = 456
    store = RoomStore(tmp_path / "rooms.sqlite3")
    room = store.create_test_room(chat_id=user_id, host_id=user_id, player_limit=5)
    store.start_game(room.chat_id)
    briefing = "Ваша роль: Фашист. Ваша команда: Player 1."
    game_id = "test-game"
    store.set_role_assignments(room.chat_id, game_id, [(user_id, FASCIST, briefing)])
    query = SimpleNamespace(
        data=f"role:hide:{room.chat_id}:{user_id}:{user_id}:{game_id}",
        from_user=SimpleNamespace(id=user_id),
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        effective_chat=SimpleNamespace(id=user_id, type="private"),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(bot_data={"room_store": store})
    )

    asyncio.run(toggle_role_visibility(update, context))

    query.edit_message_text.assert_awaited_once()
    assert query.edit_message_text.await_args.kwargs["text"] == (
        "Партійний квиток: Фашист"
    )
    hidden_button = query.edit_message_text.await_args.kwargs[
        "reply_markup"
    ].inline_keyboard[0][0]
    assert hidden_button.text == "Показати роль"

    query.data = f"role:show:{room.chat_id}:{user_id}:{user_id}:{game_id}"
    query.edit_message_text.reset_mock()
    asyncio.run(toggle_role_visibility(update, context))

    query.edit_message_text.assert_awaited_once()
    assert query.edit_message_text.await_args.kwargs["text"] == (
        f"{briefing}\n\nПартійний квиток: Фашист"
    )
    revealed_button = query.edit_message_text.await_args.kwargs[
        "reply_markup"
    ].inline_keyboard[0][0]
    assert revealed_button.text == "Сховати роль"


def test_role_visibility_button_rejects_other_users(tmp_path) -> None:
    user_id = 456
    query = SimpleNamespace(
        data=f"role:hide:{user_id}:{user_id}:{user_id}:test-game",
        from_user=SimpleNamespace(id=999),
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        effective_chat=SimpleNamespace(id=user_id, type="private"),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(bot_data={"room_store": AsyncMock()})
    )

    asyncio.run(toggle_role_visibility(update, context))

    query.answer.assert_awaited_once_with("Ця кнопка не для вас.", show_alert=True)
    query.edit_message_text.assert_not_awaited()
    context.application.bot_data["room_store"].get_role_details.assert_not_called()


def test_role_visibility_button_rejects_previous_game(tmp_path) -> None:
    user_id = 456
    store = RoomStore(tmp_path / "rooms.sqlite3")
    room = store.create_test_room(chat_id=user_id, host_id=user_id, player_limit=5)
    store.start_game(room.chat_id)
    store.set_role_assignments(
        room.chat_id,
        "current-game",
        [(user_id, LIBERAL, "Ваша роль: Ліберал.")],
    )
    query = SimpleNamespace(
        data=f"role:show:{room.chat_id}:{user_id}:{user_id}:previous-game",
        from_user=SimpleNamespace(id=user_id),
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        effective_chat=SimpleNamespace(id=user_id, type="private"),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(bot_data={"room_store": store})
    )

    asyncio.run(toggle_role_visibility(update, context))

    query.answer.assert_awaited_once_with(
        "Дані ролі недоступні: гру перезапущено або завершено.", show_alert=True
    )
    query.edit_message_text.assert_not_awaited()


def test_start_game_sends_role_details_and_party_ticket_with_hide_button(
    tmp_path,
) -> None:
    user_id = 456
    store = RoomStore(tmp_path / "rooms.sqlite3")
    room = store.create_test_room(chat_id=user_id, host_id=user_id, player_limit=5)
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=user_id, type="private"),
        effective_user=SimpleNamespace(id=user_id),
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(
            side_effect=[
                SimpleNamespace(message_id=message_id) for message_id in range(1, 6)
            ]
        )
    )
    context = SimpleNamespace(
        bot=bot,
        application=SimpleNamespace(bot_data={"room_store": store, "demo": True}),
    )

    asyncio.run(start_game(update, context))

    message.reply_text.assert_not_awaited()
    sent_messages = bot.send_message.await_args_list
    assert len(sent_messages) == 5
    assert store.get_role_messages(room.chat_id) == [
        (user_id, message_id) for message_id in range(1, 6)
    ]
    sent_message = sent_messages[0].kwargs
    assert "Ваша роль у Secret Hitler:" in sent_message["text"]
    assert "Партійний квиток:" in sent_message["text"]
    button = sent_message["reply_markup"].inline_keyboard[0][0]
    assert button.text == "Сховати роль"
    assert button.callback_data.startswith(f"role:hide:{user_id}:{user_id}:{user_id}:")
    assert len(button.callback_data) <= 64
    game_id = button.callback_data.rsplit(":", maxsplit=1)[1]

    test_player_messages = [call.kwargs["text"] for call in sent_messages[1:]]
    assert len(test_player_messages) == 4
    for player, send_call in zip(room.players[1:], sent_messages[1:]):
        assignment = store.get_role_details(room.chat_id, player.user_id, game_id)
        assert assignment is not None
        role, briefing = assignment
        player_message = send_call.kwargs["text"]
        assert player.display_name in player_message
        assert briefing in player_message
        assert party_ticket(role) in player_message
        test_button = send_call.kwargs["reply_markup"].inline_keyboard[0][0]
        assert test_button.text == "Сховати роль"
        assert test_button.callback_data.startswith(
            f"role:hide:{room.chat_id}:{user_id}:{player.user_id}:"
        )

    test_player = room.players[1]
    fake_role_button = sent_messages[1].kwargs["reply_markup"].inline_keyboard[0][0]
    query = SimpleNamespace(
        data=fake_role_button.callback_data,
        from_user=SimpleNamespace(id=user_id),
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
    )
    callback_update = SimpleNamespace(
        callback_query=query,
        effective_chat=SimpleNamespace(id=user_id, type="private"),
    )
    asyncio.run(toggle_role_visibility(callback_update, context))

    assignment = store.get_role_details(room.chat_id, test_player.user_id, game_id)
    assert assignment is not None
    role, briefing = assignment
    assert query.edit_message_text.await_args.kwargs["text"] == party_ticket(role)
    show_button = query.edit_message_text.await_args.kwargs[
        "reply_markup"
    ].inline_keyboard[0][0]
    assert show_button.text == "Показати роль"

    query.data = show_button.callback_data
    query.edit_message_text.reset_mock()
    asyncio.run(toggle_role_visibility(callback_update, context))

    assert query.edit_message_text.await_args.kwargs["text"] == (
        f"Тестовий гравець «{test_player.display_name}»:\n"
        f"{briefing}\n\n{party_ticket(role)}"
    )


def test_room_invite_is_created_in_host_private_chat(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=123),
    )
    context = SimpleNamespace(
        bot=SimpleNamespace(
            get_me=AsyncMock(return_value=SimpleNamespace(username="example_bot"))
        ),
        application=SimpleNamespace(bot_data={"room_store": store}),
    )

    created = asyncio.run(send_room_invite(update, context, 5))

    assert created
    room = store.get_room(123)
    assert room is not None
    assert room.host_id == 123
    message.reply_text.assert_awaited_once()
    assert (
        f"https://t.me/example_bot?start=join_{room.token}"
        in (message.reply_text.await_args.args[0])
    )
    assert message.reply_text.await_args.kwargs["reply_markup"].inline_keyboard


def test_room_invite_rejects_group_chat(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=-100, type="group"),
        effective_user=SimpleNamespace(id=123),
    )
    context = SimpleNamespace(
        bot=SimpleNamespace(get_me=AsyncMock()),
        application=SimpleNamespace(bot_data={"room_store": store}),
    )

    created = asyncio.run(send_room_invite(update, context, 5))

    assert not created
    assert store.get_room(-100) is None
    message.reply_text.assert_awaited_once_with(
        "Створіть кімнату в приватному чаті з цим ботом."
    )


def test_close_room_button_requires_confirmation(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    room = store.create_room(chat_id=123, host_id=123, player_limit=5)
    store.add_role_message(room.chat_id, 456, 789)
    query = SimpleNamespace(
        data="host:close",
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
        message=SimpleNamespace(delete=AsyncMock()),
    )
    update = SimpleNamespace(
        callback_query=query,
        effective_message=SimpleNamespace(reply_text=AsyncMock()),
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=123),
    )
    context = SimpleNamespace(
        bot=SimpleNamespace(delete_message=AsyncMock()),
        application=SimpleNamespace(bot_data={"room_store": store}),
    )

    asyncio.run(host_controls(update, context))

    assert store.get_room(123) is not None
    query.edit_message_text.assert_awaited_once()
    markup = query.edit_message_text.await_args.kwargs["reply_markup"]
    assert [button.callback_data for button in markup.inline_keyboard[0]] == [
        "host:close:confirm",
        "host:close:cancel",
    ]

    query.data = "host:close:confirm"
    query.edit_message_text.reset_mock()
    asyncio.run(host_controls(update, context))

    context.bot.delete_message.assert_awaited_once_with(chat_id=456, message_id=789)
    assert store.get_room(room.chat_id) is None
    query.message.delete.assert_awaited_once()
    query.edit_message_text.assert_not_awaited()


def test_restart_deletes_role_messages_without_status_message(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    room = store.create_room(chat_id=123, host_id=123, player_limit=5)
    store.add_role_message(room.chat_id, 456, 101)
    store.add_role_message(room.chat_id, 789, 102)
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=123),
    )
    bot = SimpleNamespace(
        delete_message=AsyncMock(side_effect=[None, TelegramError("Too old")])
    )
    context = SimpleNamespace(
        bot=bot,
        application=SimpleNamespace(bot_data={"room_store": store}),
    )

    asyncio.run(restart_game(update, context))

    assert bot.delete_message.await_args_list[0].kwargs == {
        "chat_id": 456,
        "message_id": 101,
    }
    assert bot.delete_message.await_args_list[1].kwargs == {
        "chat_id": 789,
        "message_id": 102,
    }
    assert store.get_role_messages(room.chat_id) == [(789, 102)]
    assert store.get_room(room.chat_id).status == "open"
    message.reply_text.assert_not_awaited()


def test_close_game_deletes_role_messages(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    room = store.create_room(chat_id=123, host_id=123, player_limit=5)
    store.add_role_message(room.chat_id, 456, 101)
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        effective_message=message,
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=123),
    )
    bot = SimpleNamespace(delete_message=AsyncMock())
    context = SimpleNamespace(
        bot=bot,
        application=SimpleNamespace(bot_data={"room_store": store}),
    )

    asyncio.run(close_game(update, context))

    bot.delete_message.assert_awaited_once_with(chat_id=456, message_id=101)
    assert store.get_room(room.chat_id) is None
    message.reply_text.assert_not_awaited()


def test_set_player_count_button_updates_room(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    store.create_room(chat_id=123, host_id=123, player_limit=5)
    query = SimpleNamespace(
        data="host:setcount:6",
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        effective_message=SimpleNamespace(reply_text=AsyncMock()),
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_user=SimpleNamespace(id=123),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(bot_data={"room_store": store})
    )

    asyncio.run(host_controls(update, context))

    room = store.get_room(123)
    assert room is not None
    assert room.player_limit == 6
    query.edit_message_text.assert_awaited_once()
