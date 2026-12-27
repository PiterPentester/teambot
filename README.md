# Secret Hitler Telegram Bot

A small Telegram bot for creating a player roster, sharing a join link, and privately dealing Secret Hitler roles. The game itself is played offline.

## Setup

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Copy `.env.example` to `.env` and set `TELEGRAM_BOT_TOKEN`.
3. Start the bot with `uv run python src/main.py`.
4. Open a private chat with the bot and run `/newgame`. Choose 5-20 players from the menu (or use `/newgame 8` as a shortcut).
5. Send the returned join link to each player. Players open it and press **Start** in their private chat with the bot.
6. When the room is full, run `/startgame` in your private chat with the bot.

The room creator is the host and is the only person who can manage it. No Telegram group is needed; room management and role delivery happen in private chats, while the game itself is played offline. All room state and rosters are stored in SQLite. Set `DATABASE_PATH` to choose the database location; keep that file on persistent storage when deploying.

The room link message includes inline buttons for room status, the player roster, changing the player count, starting or restarting the game, and closing the room. Closing asks for confirmation. The same actions are also available as commands.

## Commands

- `/newgame` — open a menu to choose 5–20 players and create a room. `/newgame <5-20>` is a shortcut.
- `/room` — show the current roster count, status, and invite link.
- `/players` — list joined players and their Telegram IDs.
- `/add <user ID>` — add a player by numeric Telegram user ID.
- `/remove <user ID>` — remove a player by numeric Telegram user ID.
- `/setcount <5-20>` — change the room size before the game starts.
- `/startgame` — privately send one role to each player when the room is full.
- `/restart` — make the room available for another deal while keeping its roster.
- `/closegame` — delete the room and roster.
- `/help` — show instructions.

Players need to start the bot before it can send them a private role. If a role delivery fails, some other players may already have received theirs; everyone should ignore that deal, fix access, and the host should run `/restart` before dealing again.

## Role distribution

For 5-10 players, roles follow the standard base-game distribution. For 11-20 players, this bot uses a house-rule extension: it keeps one Hitler and rounds the Fascist count to about 35% of the remaining players; all other players are Liberals. The game itself supports up to 10 players in its standard rules, so larger rooms require a group-agreed variant.

Private role messages include faction information: in 5-6 player games, Fascists know the Fascist team and Hitler, but Hitler is not told the Fascists' identities; from 7 players onward, Hitler and the Fascists are told each other's identities.

## Docker

Build the image, then run it with a persistent volume and an environment file:

```sh
docker build -t teambot .
docker run --rm --name teambot --env-file .env -v teambot-data:/data teambot
```

## Deploy to K3s on an Orange Pi

The bot only makes outbound Telegram API requests, so it does not need a Kubernetes Service, ingress, or open inbound ports. The deployment uses one replica and a persistent volume for its SQLite database.

1. Confirm the board runs a 64-bit OS: `uname -m` should report `aarch64`. The GitHub Actions workflow publishes `linux/arm64` images.
2. Push the project to GitHub and let the workflow publish the image to GHCR. Set the GHCR package visibility to **Public** for the simplest deployment. The workflow updates `k8s/deployment.yaml` to the published commit image on the default branch.
3. On the Orange Pi, clone or pull the repository and enter its directory. Create the namespace:

   ```sh
   kubectl apply -f k8s/namespace.yaml
   ```

4. Create a local `.env` file containing only `TELEGRAM_BOT_TOKEN=...` (do not commit it), then create/update the Kubernetes Secret without printing its value:

   ```sh
   kubectl -n teambot create secret generic teambot-secrets \
     --from-env-file=.env --dry-run=client -o yaml | kubectl apply -f -
   ```

5. Apply the workload and wait for it to start:

   ```sh
   kubectl apply -f k8s/deployment.yaml
   kubectl -n teambot rollout status deployment/teambot
   kubectl -n teambot logs -f deployment/teambot
   ```

K3s normally provides the `local-path` storage class by default; the claim uses the cluster's default class. Check `kubectl get storageclass` if the claim remains `Pending`. To deploy a newer image later, pull the updated repository on the Pi and re-apply `k8s/deployment.yaml`. If the GHCR package is private, configure an `imagePullSecret` for the deployment as well.
