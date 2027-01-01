export const REPO_URL = 'https://github.com/PiterPentester/teambot';

export interface RoleDistribution {
  total: number;
  liberals: number;
  fascists: number;
  hitler: number;
  isHouseRule: boolean;
  hitlerKnowsFascists: boolean;
}

/**
 * Mirrors src/roles.py:deal_roles exactly.
 * - 5–6 players: 1 Fascist, 1 Hitler (Hitler does not know Fascists)
 * - 7–8 players: 2 Fascists, 1 Hitler (mutual knowledge)
 * - 9–10 players: 3 Fascists, 1 Hitler (mutual knowledge)
 * - 11–20 players: 1 Hitler + rounded 35% of remaining seats as Fascists
 */
export function calculateRoles(playerCount: number): RoleDistribution {
  const total = Math.max(5, Math.min(20, Math.round(playerCount)));
  let fascists: number;

  if (total <= 6) {
    fascists = 1;
  } else if (total <= 8) {
    fascists = 2;
  } else if (total <= 10) {
    fascists = 3;
  } else {
    fascists = Math.floor(((total - 1) * 35 + 50) / 100);
  }

  const hitler = 1;
  const liberals = total - fascists - hitler;

  return {
    total,
    liberals,
    fascists,
    hitler,
    isHouseRule: total > 10,
    hitlerKnowsFascists: total >= 7,
  };
}

export type CommandCategory = 'All' | 'Host' | 'Players' | 'Room';

export interface BotCommand {
  command: string;
  syntax: string;
  category: Exclude<CommandCategory, 'All'>;
  description: string;
}

export const BOT_COMMANDS: BotCommand[] = [
  {
    command: '/newgame',
    syntax: '/newgame [5–20]',
    category: 'Host',
    description: 'Open the player count selector (5–20) or create a room immediately with a chosen size.',
  },
  {
    command: '/startgame',
    syntax: '/startgame',
    category: 'Host',
    description: 'Shuffle with SystemRandom and privately deliver roles and party tickets once the room is full.',
  },
  {
    command: '/restart',
    syntax: '/restart',
    category: 'Host',
    description: 'Delete prior role messages across chats and reopen the room for a fresh deal with the same roster.',
  },
  {
    command: '/closegame',
    syntax: '/closegame',
    category: 'Host',
    description: 'Delete sent role messages where Telegram permits, then remove the room and roster from SQLite.',
  },
  {
    command: '/room',
    syntax: '/room',
    category: 'Room',
    description: 'Display current room status, headcount, and the deep link invite for players.',
  },
  {
    command: '/setcount',
    syntax: '/setcount <5–20>',
    category: 'Room',
    description: 'Adjust the target player count before dealing begins without recreating the room.',
  },
  {
    command: '/players',
    syntax: '/players',
    category: 'Players',
    description: 'List every joined player along with their numeric Telegram user ID.',
  },
  {
    command: '/add',
    syntax: '/add <user_id>',
    category: 'Players',
    description: 'Manually add a player to the room using their numeric Telegram user ID.',
  },
  {
    command: '/remove',
    syntax: '/remove <user_id>',
    category: 'Players',
    description: 'Remove a player from the room by numeric Telegram user ID.',
  },
  {
    command: '/help',
    syntax: '/help',
    category: 'Room',
    description: 'Show quick setup reminders and available host controls inside private chat.',
  },
];

export type SetupMode = 'local' | 'docker' | 'k3s';

export interface SetupStep {
  number: string;
  title: string;
  detail: string;
  code?: string;
  filename?: string;
}

export const ENV_EXAMPLE = `TELEGRAM_BOT_TOKEN=replace-with-your-bot-token
LOG_LEVEL=INFO
DATABASE_PATH=data/teambot.sqlite3
DEMO=false`;

export const SETUP_GUIDES: Record<
  SetupMode,
  {
    label: string;
    subtitle: string;
    requirements: string[];
    steps: SetupStep[];
    note: string;
  }
> = {
  local: {
    label: 'Local (uv)',
    subtitle: 'Run directly on your laptop for table night or test deals with DEMO=true.',
    requirements: ['Python 3.12+', 'uv package manager', 'Telegram bot token from @BotFather'],
    steps: [
      {
        number: '01',
        title: 'Clone the repository',
        detail: 'Pull the source and step into the project root.',
        code: `git clone https://github.com/PiterPentester/teambot.git\ncd teambot`,
      },
      {
        number: '02',
        title: 'Configure environment variables',
        detail: 'Copy .env.example to .env and paste your token from @BotFather. Set DEMO=true to test a full game solo.',
        code: `cp .env.example .env\n# Edit .env and set TELEGRAM_BOT_TOKEN`,
        filename: '.env',
      },
      {
        number: '03',
        title: 'Start the bot with uv',
        detail: 'Dependencies resolve from uv.lock automatically, and SQLite initializes at DATABASE_PATH.',
        code: `uv run python src/main.py`,
      },
    ],
    note: 'Open a private chat with your bot and run /newgame. Players only need to click your invite link and tap Start — no group chat required.',
  },
  docker: {
    label: 'Docker',
    subtitle: 'Built on a minimal non-root Chainguard Python image (USER 65532) with persistent volume storage.',
    requirements: ['Docker Engine or Docker Desktop', 'Configured .env file'],
    steps: [
      {
        number: '01',
        title: 'Clone and prepare .env',
        detail: 'Create your local .env file with TELEGRAM_BOT_TOKEN before launching the container.',
        code: `git clone https://github.com/PiterPentester/teambot.git\ncd teambot\ncp .env.example .env`,
      },
      {
        number: '02',
        title: 'Build the hardened image',
        detail: 'Multi-stage Dockerfile installs locked dependencies with uv and runs as unprivileged UID 65532.',
        code: `docker build -t teambot .`,
      },
      {
        number: '03',
        title: 'Run with persistent SQLite volume',
        detail: 'Rooms and rosters survive container restarts inside the named teambot-data volume mounted at /data.',
        code: `docker run --rm --name teambot \\\n  --env-file .env \\\n  -v teambot-data:/data \\\n  teambot`,
      },
    ],
    note: 'The container sets DATABASE_PATH=/data/teambot.sqlite3 and requires zero exposed ports because it polls Telegram outbound only.',
  },
  k3s: {
    label: 'K3s (Orange Pi)',
    subtitle: 'Deploy single-replica ARM64 builds published to GHCR with zero ingress or open inbound ports.',
    requirements: ['64-bit ARM64 board (uname -m → aarch64)', 'K3s with local-path storage class', 'kubectl access'],
    steps: [
      {
        number: '01',
        title: 'Verify architecture and clone',
        detail: 'GitHub Actions publishes linux/arm64 images to GHCR and updates k8s/deployment.yaml on the default branch.',
        code: `uname -m  # expects aarch64\ngit clone https://github.com/PiterPentester/teambot.git\ncd teambot`,
      },
      {
        number: '02',
        title: 'Create the Kubernetes Secret',
        detail: 'Keep TELEGRAM_BOT_TOKEN out of Git by loading it from a local .env file without echoing values.',
        code: `kubectl create secret generic teambot-secrets \\\n  --from-env-file=.env \\\n  --dry-run=client -o yaml | kubectl apply -f -`,
      },
      {
        number: '03',
        title: 'Apply deployment and inspect logs',
        detail: 'No Service or ingress is required because TeamBot only makes outbound requests to the Telegram Bot API.',
        code: `kubectl apply -f k8s/deployment.yaml\nkubectl rollout status deployment/teambot\nkubectl logs -f deployment/teambot`,
      },
    ],
    note: 'If your GHCR package is private, attach an imagePullSecret to the Deployment. Check kubectl get storageclass if the PVC stays Pending.',
  },
};

export interface FeatureHighlight {
  number: string;
  title: string;
  summary: string;
  detail: string;
  span: 'wide' | 'normal';
}

export const FEATURE_HIGHLIGHTS: FeatureHighlight[] = [
  {
    number: '01',
    title: 'Private chats, zero group clutter',
    summary: 'Host creates a room in DM and shares a single deep link. Players tap Start once and receive their role directly.',
    detail: 'No Telegram group required · Host-only controls',
    span: 'normal',
  },
  {
    number: '02',
    title: 'Hideable role briefings with party tickets',
    summary: 'Every dealt message ships with an inline toggle that conceals your secret role and teammates while keeping your party ticket card visible.',
    detail: 'Prevents shoulder-surfing at the table',
    span: 'normal',
  },
  {
    number: '03',
    title: 'Cryptographic shuffling for 5–20 players',
    summary: 'Deals run through Python’s random.SystemRandom() using official rules for 5–10 seats and a balanced 35% Fascist house rule for 11–20.',
    detail: 'random.SystemRandom() · Exact teammate rules',
    span: 'normal',
  },
  {
    number: '04',
    title: 'Automatic chat cleanup on restart',
    summary: 'Running /restart or /closegame deletes sent role and party-ticket messages across player chats so previous rounds never linger.',
    detail: 'Reports any messages Telegram blocks from deletion',
    span: 'normal',
  },
  {
    number: '05',
    title: 'Solo dry-run mode before game night',
    summary: 'Flip DEMO=true in your .env file and /newgame fills a test room automatically, forwarding every simulated role briefing to you on /startgame.',
    detail: 'Zero extra test accounts required',
    span: 'normal',
  },
  {
    number: '06',
    title: 'Hardened container & outbound-only design',
    summary: 'Ships as a minimal Chainguard Python image running as UID 65532 with SQLite persistence. Makes outbound Telegram API requests only.',
    detail: 'Zero open ports · K3s ARM64 ready · bandit & grype in Makefile',
    span: 'wide',
  },
];
