import secrets
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

MIN_PLAYERS = 5
MAX_PLAYERS = 20


def validate_player_count(player_count: int) -> None:
    if not MIN_PLAYERS <= player_count <= MAX_PLAYERS:
        raise ValueError(
            f"Кількість гравців має бути від {MIN_PLAYERS} до {MAX_PLAYERS}."
        )


@dataclass(frozen=True)
class Player:
    user_id: int
    name: str
    username: str | None

    @property
    def display_name(self) -> str:
        if self.username:
            return f"{self.name} (@{self.username}, ID: {self.user_id})"
        return f"{self.name} (ID: {self.user_id})"


@dataclass(frozen=True)
class Room:
    chat_id: int
    host_id: int
    token: str
    player_limit: int
    status: str
    players: tuple[Player, ...]


class RoomStore:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS rooms (
                    chat_id INTEGER PRIMARY KEY,
                    host_id INTEGER NOT NULL,
                    token TEXT NOT NULL UNIQUE,
                    player_limit INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open'
                );
                CREATE TABLE IF NOT EXISTS players (
                    chat_id INTEGER NOT NULL REFERENCES rooms(chat_id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    username TEXT,
                    PRIMARY KEY (chat_id, user_id)
                );
                CREATE TABLE IF NOT EXISTS role_assignments (
                    chat_id INTEGER NOT NULL REFERENCES rooms(chat_id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    briefing TEXT NOT NULL DEFAULT '',
                    game_id TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (chat_id, user_id)
                );
                CREATE TABLE IF NOT EXISTS role_messages (
                    chat_id INTEGER NOT NULL REFERENCES rooms(chat_id) ON DELETE CASCADE,
                    recipient_chat_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    PRIMARY KEY (chat_id, recipient_chat_id, message_id)
                );
                """
            )
            role_assignment_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(role_assignments)")
            }
            if "briefing" not in role_assignment_columns:
                connection.execute(
                    "ALTER TABLE role_assignments "
                    "ADD COLUMN briefing TEXT NOT NULL DEFAULT ''"
                )
            if "game_id" not in role_assignment_columns:
                connection.execute(
                    "ALTER TABLE role_assignments "
                    "ADD COLUMN game_id TEXT NOT NULL DEFAULT ''"
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _load_room(self, connection: sqlite3.Connection, chat_id: int) -> Room | None:
        row = connection.execute(
            "SELECT chat_id, host_id, token, player_limit, status FROM rooms WHERE chat_id = ?",
            (chat_id,),
        ).fetchone()
        if row is None:
            return None
        players = connection.execute(
            "SELECT user_id, name, username FROM players WHERE chat_id = ? ORDER BY rowid",
            (chat_id,),
        ).fetchall()
        return Room(
            chat_id=row["chat_id"],
            host_id=row["host_id"],
            token=row["token"],
            player_limit=row["player_limit"],
            status=row["status"],
            players=tuple(
                Player(
                    user_id=player["user_id"],
                    name=player["name"],
                    username=player["username"],
                )
                for player in players
            ),
        )

    def get_room(self, chat_id: int) -> Room | None:
        with self._connection() as connection:
            return self._load_room(connection, chat_id)

    def get_room_by_token(self, token: str) -> Room | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT chat_id FROM rooms WHERE token = ?", (token,)
            ).fetchone()
            return self._load_room(connection, row["chat_id"]) if row else None

    def create_room(self, chat_id: int, host_id: int, player_limit: int) -> Room:
        validate_player_count(player_limit)
        if self.get_room(chat_id) is not None:
            raise ValueError(
                "У цьому приватному чаті вже є кімната. Використайте /setcount, щоб змінити розмір, "
                "/restart для скидання або /closegame для створення нової кімнати."
            )
        token = secrets.token_urlsafe(12)
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO rooms (chat_id, host_id, token, player_limit) VALUES (?, ?, ?, ?)",
                (chat_id, host_id, token, player_limit),
            )
        room = self.get_room(chat_id)
        if room is None:
            raise RuntimeError("Створення кімнати не збереглось.")
        return room

    def create_test_room(self, chat_id: int, host_id: int, player_limit: int) -> Room:
        room = self.create_room(chat_id, host_id, player_limit)
        self.add_player(
            room.chat_id,
            Player(user_id=host_id, name="Ведучий (ви)", username=None),
        )
        for index in range(1, player_limit):
            self.add_player(
                room.chat_id,
                Player(
                    user_id=-(1_000_000 + index),
                    name=f"Тест-гравець {index}",
                    username=None,
                ),
            )
        return self.get_room(room.chat_id) or room

    def _require_open_room(
        self, connection: sqlite3.Connection, chat_id: int
    ) -> sqlite3.Row:
        room = connection.execute(
            "SELECT status, player_limit FROM rooms WHERE chat_id = ?", (chat_id,)
        ).fetchone()
        if room is None:
            raise ValueError(
                "У цьому приватному чаті немає кімнати. Створіть її командою /newgame."
            )
        if room["status"] != "open":
            raise ValueError(
                "Гра вже розпочалася. Використайте /restart перед зміною складу."
            )
        return room

    def add_player(self, chat_id: int, player: Player) -> bool:
        with self._connection() as connection:
            room = self._require_open_room(connection, chat_id)
            existing = connection.execute(
                "SELECT 1 FROM players WHERE chat_id = ? AND user_id = ?",
                (chat_id, player.user_id),
            ).fetchone()
            if existing:
                return False
            count = connection.execute(
                "SELECT COUNT(*) FROM players WHERE chat_id = ?", (chat_id,)
            ).fetchone()[0]
            if count >= room["player_limit"]:
                raise ValueError("Кімната заповнена.")
            connection.execute(
                "INSERT INTO players (chat_id, user_id, name, username) VALUES (?, ?, ?, ?)",
                (chat_id, player.user_id, player.name, player.username),
            )
        return True

    def remove_player(self, chat_id: int, user_id: int) -> bool:
        with self._connection() as connection:
            self._require_open_room(connection, chat_id)
            cursor = connection.execute(
                "DELETE FROM players WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            )
            return cursor.rowcount > 0

    def set_player_limit(self, chat_id: int, player_limit: int) -> None:
        validate_player_count(player_limit)
        with self._connection() as connection:
            self._require_open_room(connection, chat_id)
            count = connection.execute(
                "SELECT COUNT(*) FROM players WHERE chat_id = ?", (chat_id,)
            ).fetchone()[0]
            if player_limit < count:
                raise ValueError(f"Спочатку видаліть гравців: у кімнаті вже є {count}.")
            connection.execute(
                "UPDATE rooms SET player_limit = ? WHERE chat_id = ?",
                (player_limit, chat_id),
            )

    def start_game(self, chat_id: int) -> Room:
        with self._connection() as connection:
            room = self._require_open_room(connection, chat_id)
            count = connection.execute(
                "SELECT COUNT(*) FROM players WHERE chat_id = ?", (chat_id,)
            ).fetchone()[0]
            if count != room["player_limit"]:
                raise ValueError(
                    f"Додайте гравців до заповнення кімнати ({count}/{room['player_limit']})."
                )
            connection.execute(
                "UPDATE rooms SET status = 'started' WHERE chat_id = ?", (chat_id,)
            )
        started_room = self.get_room(chat_id)
        if started_room is None:
            raise RuntimeError("Кімната зникла під час запуску гри.")
        return started_room

    def restart_game(self, chat_id: int) -> Room:
        with self._connection() as connection:
            if (
                connection.execute(
                    "SELECT 1 FROM rooms WHERE chat_id = ?", (chat_id,)
                ).fetchone()
                is None
            ):
                raise ValueError("У цьому приватному чаті немає кімнати.")
            connection.execute(
                "DELETE FROM role_assignments WHERE chat_id = ?", (chat_id,)
            )
            connection.execute(
                "UPDATE rooms SET status = 'open' WHERE chat_id = ?", (chat_id,)
            )
        restarted_room = self.get_room(chat_id)
        if restarted_room is None:
            raise RuntimeError("Кімната зникла під час перезапуску гри.")
        return restarted_room

    def close_room(self, chat_id: int) -> bool:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM rooms WHERE chat_id = ?", (chat_id,)
            )
            return cursor.rowcount > 0

    def set_role_assignments(
        self, chat_id: int, game_id: str, assignments: list[tuple[int, str, str]]
    ) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM role_assignments WHERE chat_id = ?", (chat_id,)
            )
            connection.executemany(
                """
                INSERT INTO role_assignments (
                    chat_id, user_id, role, briefing, game_id
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    (chat_id, user_id, role, briefing, game_id)
                    for user_id, role, briefing in assignments
                ),
            )

    def get_role_details(
        self, chat_id: int, user_id: int, game_id: str
    ) -> tuple[str, str] | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT role_assignments.role, role_assignments.briefing
                FROM role_assignments
                JOIN rooms ON rooms.chat_id = role_assignments.chat_id
                WHERE role_assignments.user_id = ?
                    AND role_assignments.chat_id = ?
                    AND role_assignments.game_id = ?
                    AND rooms.status = 'started'
                    AND role_assignments.briefing != ''
                LIMIT 1
                """,
                (user_id, chat_id, game_id),
            ).fetchone()
            return (row["role"], row["briefing"]) if row else None

    def add_role_message(
        self, chat_id: int, recipient_chat_id: int, message_id: int
    ) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO role_messages (chat_id, recipient_chat_id, message_id)
                VALUES (?, ?, ?)
                """,
                (chat_id, recipient_chat_id, message_id),
            )

    def get_role_messages(self, chat_id: int) -> list[tuple[int, int]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT recipient_chat_id, message_id
                FROM role_messages
                WHERE chat_id = ?
                ORDER BY recipient_chat_id, message_id
                """,
                (chat_id,),
            ).fetchall()
            return [(row["recipient_chat_id"], row["message_id"]) for row in rows]

    def remove_role_message(
        self, chat_id: int, recipient_chat_id: int, message_id: int
    ) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                DELETE FROM role_messages
                WHERE chat_id = ? AND recipient_chat_id = ? AND message_id = ?
                """,
                (chat_id, recipient_chat_id, message_id),
            )
