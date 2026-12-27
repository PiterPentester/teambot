import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from main import host_controls, send_room_invite
from roles import FASCIST, HITLER, LIBERAL, deal_roles, private_role_briefing
from room_store import Player, RoomStore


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


@pytest.mark.parametrize("player_count", [4, 21])
def test_role_deal_rejects_counts_outside_supported_range(player_count: int) -> None:
    with pytest.raises(ValueError, match="between 5 and 20"):
        deal_roles(player_count)


@pytest.mark.parametrize("player_count", [5, 6])
def test_fascist_knows_hitler_but_hitler_does_not_know_fascists(
    player_count: int,
) -> None:
    roles = [FASCIST, HITLER, *([LIBERAL] * (player_count - 2))]
    names = [f"Player {index}" for index in range(player_count)]

    fascist_briefing = private_role_briefing(roles, names, 0)
    hitler_briefing = private_role_briefing(roles, names, 1)

    assert "Player 1 (Hitler)" in fascist_briefing
    assert "do not know their identities" in hitler_briefing
    assert "Player 0" not in hitler_briefing


@pytest.mark.parametrize("player_count", [7, 10])
def test_fascist_and_hitler_know_their_teammates_in_larger_games(
    player_count: int,
) -> None:
    roles = [FASCIST, FASCIST, HITLER, *([LIBERAL] * (player_count - 3))]
    names = [f"Player {index}" for index in range(player_count)]

    first_fascist = private_role_briefing(roles, names, 0)
    second_fascist = private_role_briefing(roles, names, 1)
    hitler = private_role_briefing(roles, names, 2)

    assert "Player 1" in first_fascist
    assert "Player 2 (Hitler)" in first_fascist
    assert "Player 0" in second_fascist
    assert "Player 2" in second_fascist
    assert "Player 0" in hitler
    assert "Player 1" in hitler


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
    with pytest.raises(ValueError, match="until the room is full"):
        store.start_game(room.chat_id)
    assert store.add_player(room.chat_id, players[5])
    with pytest.raises(ValueError, match="Remove players first"):
        store.set_player_limit(room.chat_id, 5)

    started_room = store.start_game(room.chat_id)
    assert started_room.status == "started"
    with pytest.raises(ValueError, match="game has started"):
        store.add_player(room.chat_id, Player(user_id=20, name="Extra", username=None))

    reopened_store = RoomStore(database_path)
    persisted = reopened_store.get_room_by_token(room.token)
    assert persisted is not None
    assert persisted.status == "started"
    assert len(persisted.players) == 6

    restarted = reopened_store.restart_game(room.chat_id)
    assert restarted.status == "open"
    assert len(restarted.players) == 6
    assert reopened_store.remove_player(room.chat_id, players[0].user_id)
    assert reopened_store.close_room(room.chat_id)
    assert reopened_store.get_room(room.chat_id) is None


def test_room_size_is_limited_to_five_through_twenty(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")

    for count in (4, 21):
        with pytest.raises(ValueError, match="between 5 and 20"):
            store.create_room(chat_id=count, host_id=1, player_limit=count)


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
        "Create a room in a private chat with this bot."
    )


def test_close_room_button_requires_confirmation(tmp_path) -> None:
    store = RoomStore(tmp_path / "rooms.sqlite3")
    store.create_room(chat_id=123, host_id=123, player_limit=5)
    query = SimpleNamespace(
        data="host:close",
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

    assert store.get_room(123) is not None
    query.edit_message_text.assert_awaited_once()
    markup = query.edit_message_text.await_args.kwargs["reply_markup"]
    assert [button.callback_data for button in markup.inline_keyboard[0]] == [
        "host:close:confirm",
        "host:close:cancel",
    ]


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
