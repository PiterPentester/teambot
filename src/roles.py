import random

LIBERAL = "Ліберал"
FASCIST = "Фашист"
HITLER = "Гітлер"


def deal_roles(player_count: int) -> list[str]:
    if not 5 <= player_count <= 20:
        raise ValueError("Кількість гравців має бути від 5 до 20.")

    if player_count <= 6:
        fascist_count = 1
    elif player_count <= 8:
        fascist_count = 2
    elif player_count <= 10:
        fascist_count = 3
    else:
        fascist_count = ((player_count - 1) * 35 + 50) // 100

    roles = (
        [LIBERAL] * (player_count - fascist_count - 1)
        + [FASCIST] * fascist_count
        + [HITLER]
    )
    random.SystemRandom().shuffle(roles)
    return roles


def private_role_briefing(
    roles: list[str], player_names: list[str], player_index: int
) -> str:
    if len(roles) != len(player_names):
        raise ValueError("Для кожної ролі має бути одне ім’я гравця.")
    if not 0 <= player_index < len(roles):
        raise ValueError("Індекс гравця виходить за межі розданого складу.")

    role = roles[player_index]
    message = f"Ваша роль у Secret Hitler: {role}."
    if role == FASCIST:
        team = [
            f"{name} (Гітлер)" if teammate_role == HITLER else name
            for index, (name, teammate_role) in enumerate(zip(player_names, roles))
            if index != player_index and teammate_role in (FASCIST, HITLER)
        ]
        message += (
            " Ваша команда фашистів, включно з Гітлером:\n• " + "\n• ".join(team) + "."
        )
    elif role == HITLER and len(roles) > 6:
        message += " Фашисти знають, хто ви, але ви не знаєте їхніх ідентичностей."
    elif role == HITLER:
        fascists = [
            name
            for name, teammate_role in zip(player_names, roles)
            if teammate_role == FASCIST
        ]
        message += " Ваші товариші-фашисти:\n• " + "\n• ".join(fascists) + "."
    return message


def party_ticket(role: str) -> str:
    if role not in (LIBERAL, FASCIST, HITLER):
        raise ValueError("Невідома роль.")
    faction = FASCIST if role in (FASCIST, HITLER) else LIBERAL
    return f"Партійний квиток: {faction}"
