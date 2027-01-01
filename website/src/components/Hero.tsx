import { useState } from 'react';
import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import heroImage from '../assets/images/hero_tabletop_noir_1798800057585.jpg';
import { REPO_URL } from '../data/teambot';

const HERO_FACTS = [
  { label: 'Capacity', value: '5–20 players' },
  { label: 'Shuffling', value: 'SystemRandom CSPRNG' },
  { label: 'Runtime', value: 'Python 3.12 · SQLite' },
  { label: 'Exposure', value: 'Zero open ports' },
];

export function Hero() {
  const [imgFailed, setImgFailed] = useState(false);

  return (
    <section id="top" className="relative overflow-hidden border-b border-white/[0.08]">
      <div className="relative mx-auto max-w-6xl px-6">
        <div className="relative min-h-[540px] lg:min-h-[600px] flex items-center py-20 lg:py-24">
          {/* Background Editorial Media */}
          <div className="pointer-events-none absolute -inset-x-6 inset-y-0 lg:-right-24 overflow-hidden">
            {!imgFailed ? (
              <img
                src={heroImage}
                alt="Matte black envelopes and a crimson folded card laid on a dark wooden tabletop under tungsten rim light"
                referrerPolicy="no-referrer"
                onError={() => setImgFailed(true)}
                className="h-full w-full object-cover object-[72%_center] opacity-85"
              />
            ) : (
              <div className="h-full w-full bg-[radial-gradient(circle_at_75%_45%,rgba(217,67,54,0.18),transparent_52%),linear-gradient(135deg,#0B0C0E_0%,#14161B_100%)]" />
            )}
            <div className="absolute inset-0 bg-gradient-to-r from-[#0B0C0E] via-[#0B0C0E]/90 to-[#0B0C0E]/20" />
            <div className="absolute inset-0 bg-gradient-to-t from-[#0B0C0E] via-transparent to-[#0B0C0E]/45" />
          </div>

          {/* Primary Content Column */}
          <div className="relative z-10 max-w-2xl">
            <p className="text-sm font-medium text-[#D94336] tracking-wide mb-5">
              Open-source Telegram organizer for offline Secret Hitler
            </p>

            <h1 className="font-display text-[clamp(2.5rem,5vw,4rem)] font-bold leading-[1.06] tracking-tight text-[#F7F8FA]">
              Deal secret roles privately. Play together at the table.
            </h1>

            <p className="mt-6 max-w-xl text-base lg:text-lg leading-relaxed text-[#B5BAC2]">
              TeamBot creates a private room, generates a single invite link, and sends each player their role and party ticket directly in Telegram. No group chat, no lost cards, and no open server ports.
            </p>

            <div className="mt-9 flex flex-wrap items-center gap-5">
              <a
                href="#setup"
                className="inline-flex h-12 items-center gap-2 rounded-md bg-[#D94336] px-6 text-sm font-semibold text-white whitespace-nowrap shrink-0 transition-colors duration-150 hover:bg-[#E65245] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336] focus-visible:ring-offset-2 focus-visible:ring-offset-[#0B0C0E]"
              >
                Quick setup guide
                <ArrowDownRight className="h-4 w-4" aria-hidden="true" />
              </a>

              <a
                href={REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-12 items-center gap-1.5 text-sm font-medium text-[#D1D5DB] whitespace-nowrap shrink-0 transition-colors duration-150 hover:text-white underline decoration-white/25 underline-offset-4 hover:decoration-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336] rounded-sm"
              >
                Inspect source on GitHub
                <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>
      </div>

      {/* Full-width Factual Strip */}
      <div className="border-t border-white/[0.08] bg-[#0E1014]">
        <dl className="mx-auto grid max-w-6xl grid-cols-2 lg:grid-cols-4 divide-y divide-white/[0.06] lg:divide-y-0 lg:divide-x px-0 lg:px-6">
          {HERO_FACTS.map((fact) => (
            <div key={fact.label} className="px-6 py-5 lg:py-6">
              <dt className="text-xs text-[#9CA3AF]">{fact.label}</dt>
              <dd className="mt-1 font-mono text-sm font-medium text-[#F2F3F5] tabular-nums">
                {fact.value}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
