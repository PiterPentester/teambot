import { REPO_URL } from '../data/teambot';

export function Footer() {
  return (
    <footer className="border-t border-white/[0.08] bg-[#0B0C0E]">
      <div className="mx-auto max-w-6xl px-6 py-12 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <a
            href="#top"
            className="font-display text-base font-bold tracking-tight text-[#F2F3F5]"
          >
            TeamBot
          </a>
          <p className="mt-1.5 text-xs text-[#8E95A2]">
            PiterPentester/teambot · Self-hosted Telegram organizer for offline Secret Hitler
          </p>
        </div>

        <nav aria-label="Footer" className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-[#9CA3AF]">
          <a href="#features" className="hover:text-white transition-colors">
            Features
          </a>
          <a href="#roles" className="hover:text-white transition-colors">
            Roles
          </a>
          <a href="#commands" className="hover:text-white transition-colors">
            Commands
          </a>
          <a href="#setup" className="hover:text-white transition-colors">
            Setup
          </a>
          <a
            href={REPO_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="hover:text-white transition-colors"
          >
            GitHub
          </a>
        </nav>
      </div>
    </footer>
  );
}
