import { useState } from 'react';
import dossierImage from '../assets/images/feature_tabletop_dossier_1798800057734.jpg';
import { FEATURE_HIGHLIGHTS } from '../data/teambot';

export function FeatureHighlights() {
  const [imgFailed, setImgFailed] = useState(false);

  return (
    <section id="features" className="py-20 lg:py-28 border-b border-white/[0.08]">
      <div className="mx-auto max-w-6xl px-6">
        <div className="max-w-2xl mb-14">
          <p className="text-sm font-medium text-[#D94336] mb-3">Why TeamBot</p>
          <h2 className="font-display text-[clamp(1.75rem,3.2vw,2.5rem)] font-bold leading-tight tracking-tight text-[#F7F8FA]">
            Built for smooth game nights and disciplined self-hosting
          </h2>
          <p className="mt-4 text-base leading-relaxed text-[#A1A7B3]">
            Every room lives in SQLite, every deal runs through the operating system CSPRNG, and the entire bot operates over outbound Telegram polling with zero exposed ports.
          </p>
        </div>

        {/* Asymmetric Editorial Bento Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 items-stretch">
          {/* Lead Visual Card spanning 2 cols on desktop */}
          <figure className="relative overflow-hidden rounded-xl border border-white/[0.08] bg-[#121418] md:col-span-2 lg:row-span-2 flex flex-col">
            <div className="relative flex-1 min-h-[260px] lg:min-h-[340px] overflow-hidden">
              {!imgFailed ? (
                <img
                  src={dossierImage}
                  alt="Minimalist dark slate table holding a smartphone beside two wax-sealed charcoal envelopes and a deep crimson sleeve"
                  referrerPolicy="no-referrer"
                  onError={() => setImgFailed(true)}
                  className="h-full w-full object-cover object-center"
                />
              ) : (
                <div className="h-full w-full bg-[radial-gradient(circle_at_80%_30%,rgba(217,67,54,0.22),transparent_48%),linear-gradient(160deg,#121418_0%,#191C22_100%)]" />
              )}
              <div className="absolute inset-0 bg-gradient-to-t from-[#121418] via-[#121418]/25 to-transparent" />
            </div>

            <figcaption className="p-6 lg:p-8 flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-t border-white/[0.06]">
              <div className="max-w-lg">
                <h3 className="font-display text-xl lg:text-2xl font-semibold text-[#F7F8FA]">
                  Replace fragile paper envelopes without losing the tabletop feel
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#A1A7B3]">
                  The creator of the room acts as host and retains exclusive control. Players open their invite link, press Start, and keep their phones face down once roles arrive.
                </p>
              </div>
              <span className="text-xs font-mono text-[#9CA3AF] whitespace-nowrap shrink-0 tabular-nums">
                Bot UI: Ukrainian · 10 commands
              </span>
            </figcaption>
          </figure>

          {/* First 2 numbered capability cards beside visual */}
          {FEATURE_HIGHLIGHTS.slice(0, 2).map((feature) => (
            <article
              key={feature.number}
              className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#121418] p-6 lg:p-7 transition-colors duration-150 hover:border-white/[0.16]"
            >
              <div>
                <span className="font-mono text-xs text-[#D94336] tabular-nums">
                  {feature.number}.
                </span>
                <h3 className="mt-3 font-display text-lg font-semibold leading-snug text-[#F7F8FA]">
                  {feature.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[#A1A7B3]">
                  {feature.summary}
                </p>
              </div>
              <p className="mt-6 pt-4 border-t border-white/[0.06] text-xs text-[#8E95A2]">
                {feature.detail}
              </p>
            </article>
          ))}

          {/* Remaining 4 cards cleanly paced across 3-col bottom row(s) */}
          {FEATURE_HIGHLIGHTS.slice(2).map((feature) => (
            <article
              key={feature.number}
              className={`flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#121418] p-6 lg:p-7 transition-colors duration-150 hover:border-white/[0.16] ${
                feature.span === 'wide' ? 'md:col-span-2' : ''
              }`}
            >
              <div>
                <span className="font-mono text-xs text-[#D94336] tabular-nums">
                  {feature.number}.
                </span>
                <h3 className="mt-3 font-display text-lg font-semibold leading-snug text-[#F7F8FA]">
                  {feature.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[#A1A7B3]">
                  {feature.summary}
                </p>
              </div>
              <p className="mt-6 pt-4 border-t border-white/[0.06] text-xs text-[#8E95A2]">
                {feature.detail}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
