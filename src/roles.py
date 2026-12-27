import random

LIBERAL = "Liberal"
FASCIST = "Fascist"
HITLER = "Hitler"


def deal_roles(player_count: int) -> list[str]:
    if not 5 <= player_count <= 20:
        raise ValueError("Player count must be between 5 and 20.")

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
        raise ValueError("There must be one player name for every role.")
    if not 0 <= player_index < len(roles):
        raise ValueError("Player index is outside the dealt roster.")

    role = roles[player_index]
    message = f"Your Secret Hitler role is: {role}."
    if role == FASCIST:
        team = [
            f"{name} (Hitler)" if teammate_role == HITLER else name
            for index, (name, teammate_role) in enumerate(zip(player_names, roles))
            if index != player_index and teammate_role in (FASCIST, HITLER)
        ]
        message += " Your Fascist team, including Hitler: " + ", ".join(team) + "."
    elif role == HITLER and len(roles) <= 6:
        message += (
            " The Fascists know who you are, but you do not know their identities."
        )
    elif role == HITLER:
        fascists = [
            name
            for name, teammate_role in zip(player_names, roles)
            if teammate_role == FASCIST
        ]
        message += " Your Fascist teammates are: " + ", ".join(fascists) + "."
    return message
