import { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { calculateRoles } from '../data/teambot';

type PreviewRole = 'liberal' | 'fascist' | 'hitler';

const PRESET_COUNTS = [5, 7, 10, 12, 16, 20];

export function RoleSimulator() {
  const [playerCount, setPlayerCount] = useState(7);
  const [previewRole, setPreviewRole] = useState<PreviewRole>('fascist');
  const [roleHidden, setRoleHidden] = useState(false);

  const dist = calculateRoles(playerCount);
  const liberalPct = (dist.liberals / dist.total) * 100;
  const fascistPct = (dist.fascists / dist.total) * 100;
  const hitlerPct = (dist.hitler / dist.total) * 100;

  const briefingText = (() => {
    if (previewRole === 'liberal') {
      return {
        roleLabel: 'Liberal',
        ticketLabel: 'Liberal',
        detail: 'You do not know anyone else’s alignment. Find and stop the Fascist team at the table.',
        accent: 'text-[#7EB8D4]',
        barColor: 'bg-[#6BA3BE]',
      };
    }
    if (previewRole === 'fascist') {
      return {
        roleLabel: 'Fascist',
        ticketLabel: 'Fascist',
        detail: 'Your teammates are shown in this briefing, including who holds the Hitler role.',
        accent: 'text-[#E5675B]',
        barColor: 'bg-[#D94336]',
      };
    }
    return {
      roleLabel: 'Hitler',
      ticketLabel: 'Fascist',
      detail: dist.hitlerKnowsFascists
        ? `At ${dist.total} players, you and the Fascists mutually know each other’s identities.`
        : `At ${dist.total} players, Fascists know who you are — but you do not know who they are.`,
      accent: 'text-[#E5C185]',
      barColor: 'bg-[#C6A46D]',
    };
  })();

  return (
    <section id="roles" className="py-20 lg:py-28 border-b border-white/[0.08] bg-[#0E1014]">
      <div className="mx-auto max-w-6xl px-6">
        <div className="max-w-2xl mb-12">
          <p className="text-sm font-medium text-[#D94336] mb-3">Interactive role dealer</p>
          <h2 className="font-display text-[clamp(1.75rem,3.2vw,2.5rem)] font-bold leading-tight tracking-tight text-[#F7F8FA]">
            Exact faction balancing from 5 to 20 seats
          </h2>
          <p className="mt-4 text-base leading-relaxed text-[#A1A7B3]">
            Mirrors the distribution logic in <span className="font-mono text-[#E5E7EB]">src/roles.py</span>. Preview how private briefings and hideable party tickets behave before you host a round.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
          {/* Distribution Calculator */}
          <div className="lg:col-span-7 rounded-xl border border-white/[0.08] bg-[#121418] p-6 lg:p-8 flex flex-col justify-between">
            <div>
              <div className="flex flex-wrap items-baseline justify-between gap-4">
                <label
                  htmlFor="player-count-slider"
                  className="font-display text-lg font-semibold text-[#F7F8FA]"
                >
                  Player count
                </label>
                <span className="font-mono text-3xl font-semibold text-[#F7F8FA] tabular-nums">
                  {dist.total}
                  <span className="ml-2 text-sm font-normal text-[#9CA3AF]">players</span>
                </span>
              </div>

              <div className="mt-5">
                <input
                  id="player-count-slider"
                  type="range"
                  min={5}
                  max={20}
                  step={1}
                  value={playerCount}
                  onChange={(e) => setPlayerCount(Number(e.target.value))}
                  className="role-slider"
                  aria-describedby="player-rule-note"
                />
                <div className="mt-3 flex justify-between font-mono text-xs text-[#8E95A2] tabular-nums">
                  <span>5</span>
                  <span>10 (base max)</span>
                  <span>20</span>
                </div>
              </div>

              <div className="mt-6 flex flex-wrap items-center gap-2">
                {PRESET_COUNTS.map((count) => {
                  const active = playerCount === count;
                  return (
                    <button
                      key={count}
                      type="button"
                      onClick={() => setPlayerCount(count)}
                      className={`h-9 min-w-[44px] rounded-md px-3 font-mono text-xs font-medium tabular-nums transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336] ${
                        active
                          ? 'bg-[#F2F3F5] text-[#0B0C0E]'
                          : 'bg-white/[0.05] text-[#B5BAC2] hover:bg-white/[0.1] hover:text-white'
                      }`}
                    >
                      {count}
                    </button>
                  );
                })}
              </div>

              {/* Stacked Proportional Bar */}
              <div className="mt-8">
                <div
                  className="flex h-3 w-full overflow-hidden rounded-full bg-white/[0.06]"
                  role="img"
                  aria-label={`${dist.liberals} Liberals, ${dist.fascists} Fascists, 1 Hitler`}
                >
                  <div
                    style={{ width: `${liberalPct}%` }}
                    className="h-full bg-[#6BA3BE] transition-[width] duration-200 ease-out"
                  />
                  <div
                    style={{ width: `${fascistPct}%` }}
                    className="h-full bg-[#D94336] transition-[width] duration-200 ease-out"
                  />
                  <div
                    style={{ width: `${hitlerPct}%` }}
                    className="h-full bg-[#C6A46D] transition-[width] duration-200 ease-out"
                  />
                </div>

                <dl className="mt-6 grid grid-cols-3 gap-4 border-t border-white/[0.06] pt-6">
                  <div>
                    <dt className="flex items-center gap-2 text-xs text-[#9CA3AF]">
                      <span className="h-2.5 w-2.5 rounded-xs bg-[#6BA3BE]" aria-hidden="true" />
                      Liberals
                    </dt>
                    <dd className="mt-1.5 font-mono text-2xl font-semibold text-[#F7F8FA] tabular-nums">
                      {dist.liberals}
                    </dd>
                  </div>
                  <div>
                    <dt className="flex items-center gap-2 text-xs text-[#9CA3AF]">
                      <span className="h-2.5 w-2.5 rounded-xs bg-[#D94336]" aria-hidden="true" />
                      Fascists
                    </dt>
                    <dd className="mt-1.5 font-mono text-2xl font-semibold text-[#F7F8FA] tabular-nums">
                      {dist.fascists}
                    </dd>
                  </div>
                  <div>
                    <dt className="flex items-center gap-2 text-xs text-[#9CA3AF]">
                      <span className="h-2.5 w-2.5 rounded-xs bg-[#C6A46D]" aria-hidden="true" />
                      Hitler
                    </dt>
                    <dd className="mt-1.5 font-mono text-2xl font-semibold text-[#F7F8FA] tabular-nums">
                      {dist.hitler}
                    </dd>
                  </div>
                </dl>
              </div>
            </div>

            <div
              id="player-rule-note"
              className="mt-8 border-t border-white/[0.06] pt-5 flex flex-col gap-1.5 text-sm text-[#A1A7B3]"
            >
              <p>
                <span className="font-medium text-[#F2F3F5]">Knowledge rule:</span>{' '}
                {dist.hitlerKnowsFascists
                  ? 'Hitler and Fascists both see each other’s names.'
                  : 'Fascists see Hitler, but Hitler does not see the Fascists.'}
              </p>
              <p className="text-xs text-[#8E95A2]">
                {dist.isHouseRule
                  ? 'Large-table house rule (11–20 players): 1 Hitler plus rounded 35% of remaining seats as Fascists.'
                  : 'Standard Secret Hitler base-game distribution (5–10 players).'}
              </p>
            </div>
          </div>

          {/* Interactive Party Ticket / Message Preview */}
          <div className="lg:col-span-5 rounded-xl border border-white/[0.08] bg-[#121418] p-6 lg:p-8 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-4">
                <h3 className="font-display text-lg font-semibold text-[#F7F8FA]">
                  Private message preview
                </h3>
                <span className="text-xs text-[#8E95A2]">DM simulation</span>
              </div>

              <div className="mt-5 inline-flex w-full rounded-lg bg-[#0B0C0E] p-1 border border-white/[0.06]">
                {(['liberal', 'fascist', 'hitler'] as PreviewRole[]).map((role) => (
                  <button
                    key={role}
                    type="button"
                    onClick={() => setPreviewRole(role)}
                    className={`flex-1 h-9 rounded-md text-xs font-medium capitalize transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336] ${
                      previewRole === role
                        ? 'bg-[#1B1F27] text-[#F7F8FA]'
                        : 'text-[#9CA3AF] hover:text-white'
                    }`}
                  >
                    {role}
                  </button>
                ))}
              </div>

              {/* Simulated Telegram DM card */}
              <div className="mt-6 rounded-lg border border-white/[0.08] bg-[#0B0C0E] p-5">
                <div className="flex items-center justify-between pb-3 border-b border-white/[0.06]">
                  <span className="text-xs font-medium text-[#9CA3AF]">Party ticket</span>
                  <span className="font-mono text-sm font-semibold text-[#F7F8FA]">
                    {briefingText.ticketLabel}
                  </span>
                </div>

                <div className="pt-4 min-h-[124px] flex flex-col justify-center">
                  {roleHidden ? (
                    <div className="py-2">
                      <p className="font-mono text-xs text-[#8E95A2]">
                        Secret role and teammate names are hidden.
                      </p>
                      <p className="mt-2 text-sm text-[#A1A7B3]">
                        Only your party ticket remains visible when passing a phone or checking during table debate.
                      </p>
                    </div>
                  ) : (
                    <div>
                      <p className="text-xs text-[#9CA3AF]">Your secret role</p>
                      <p className={`mt-1 font-display text-2xl font-bold ${briefingText.accent}`}>
                        {briefingText.roleLabel}
                      </p>
                      <p className="mt-2.5 text-sm leading-relaxed text-[#B5BAC2]">
                        {briefingText.detail}
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setRoleHidden((prev) => !prev)}
              className="mt-6 inline-flex h-11 w-full items-center justify-center gap-2 rounded-md border border-white/[0.14] bg-white/[0.04] px-4 text-sm font-medium text-[#F2F3F5] transition-colors duration-150 hover:bg-white/[0.09] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336]"
            >
              {roleHidden ? (
                <>
                  <Eye className="h-4 w-4" aria-hidden="true" />
                  Reveal secret role
                </>
              ) : (
                <>
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                  Hide role (keep ticket visible)
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
