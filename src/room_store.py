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
            f"Player count must be between {MIN_PLAYERS} and {MAX_PLAYERS}."
        )


@dataclass(frozen=True)
class Player:
    user_id: int
    name: str
    username: str | None

    @property
    def display_name(self) -> str:
        return f"@{self.username}" if self.username else self.name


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
                """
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
                "A room already exists in this private chat. Use /setcount to change its size, "
                "/restart to reset it, or /closegame to create a new room."
            )
        token = secrets.token_urlsafe(12)
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO rooms (chat_id, host_id, token, player_limit) VALUES (?, ?, ?, ?)",
                (chat_id, host_id, token, player_limit),
            )
        room = self.get_room(chat_id)
        if room is None:
            raise RuntimeError("Room creation did not persist.")
        return room

    def _require_open_room(
        self, connection: sqlite3.Connection, chat_id: int
    ) -> sqlite3.Row:
        room = connection.execute(
            "SELECT status, player_limit FROM rooms WHERE chat_id = ?", (chat_id,)
        ).fetchone()
        if room is None:
            raise ValueError(
                "There is no room in this private chat. Create one with /newgame."
            )
        if room["status"] != "open":
            raise ValueError(
                "The game has started. Use /restart before changing the roster."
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
                raise ValueError("The room is full.")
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
                raise ValueError(
                    f"Remove players first; the room already has {count} players."
                )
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
                    f"Add players until the room is full ({count}/{room['player_limit']})."
                )
            connection.execute(
                "UPDATE rooms SET status = 'started' WHERE chat_id = ?", (chat_id,)
            )
        started_room = self.get_room(chat_id)
        if started_room is None:
            raise RuntimeError("The room disappeared while starting the game.")
        return started_room

    def restart_game(self, chat_id: int) -> Room:
        with self._connection() as connection:
            if (
                connection.execute(
                    "SELECT 1 FROM rooms WHERE chat_id = ?", (chat_id,)
                ).fetchone()
                is None
            ):
                raise ValueError("There is no room in this private chat.")
            connection.execute(
                "UPDATE rooms SET status = 'open' WHERE chat_id = ?", (chat_id,)
            )
        restarted_room = self.get_room(chat_id)
        if restarted_room is None:
            raise RuntimeError("The room disappeared while restarting the game.")
        return restarted_room

    def close_room(self, chat_id: int) -> bool:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM rooms WHERE chat_id = ?", (chat_id,)
            )
            return cursor.rowcount > 0
