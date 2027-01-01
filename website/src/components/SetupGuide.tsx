import { useState } from 'react';
import { Check, Copy, ArrowUpRight } from 'lucide-react';
import { ENV_EXAMPLE, REPO_URL, SETUP_GUIDES, type SetupMode } from '../data/teambot';

const MODES: SetupMode[] = ['local', 'docker', 'k3s'];

interface CodeBlockProps {
  id: string;
  code: string;
  label?: string;
  copiedId: string | null;
  onCopy: (id: string, value: string) => void;
}

function CodeBlock({ id, code, label, copiedId, onCopy }: CodeBlockProps) {
  const isCopied = copiedId === id;

  return (
    <div className="mt-4 overflow-hidden rounded-lg border border-white/[0.08] bg-[#0B0C0E]">
      <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-2">
        <span className="font-mono text-xs text-[#8E95A2]">{label ?? 'shell'}</span>
        <button
          type="button"
          onClick={() => onCopy(id, code)}
          className="inline-flex h-7 items-center gap-1.5 rounded px-2 text-xs font-medium text-[#B5BAC2] hover:bg-white/[0.08] hover:text-white transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336]"
        >
          {isCopied ? (
            <>
              <Check className="h-3.5 w-3.5 text-[#7EB8D4]" aria-hidden="true" />
              <span className="text-[#7EB8D4]">Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              Copy
            </>
          )}
        </button>
      </div>
      <pre className="overflow-x-auto p-4 font-mono text-xs sm:text-[13px] leading-relaxed text-[#E5E7EB]">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export function SetupGuide() {
  const [mode, setMode] = useState<SetupMode>('local');
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const guide = SETUP_GUIDES[mode];

  const handleCopy = async (id: string, value: string) => {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedId(id);
      window.setTimeout(() => {
        setCopiedId((curr) => (curr === id ? null : curr));
      }, 1600);
    } catch {
      // Clipboard API unavailable
    }
  };

  return (
    <section id="setup" className="py-20 lg:py-28 bg-[#0E1014]">
      <div className="mx-auto max-w-6xl px-6">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-12">
          <div className="max-w-2xl">
            <p className="text-sm font-medium text-[#D94336] mb-3">Quick setup</p>
            <h2 className="font-display text-[clamp(1.75rem,3.2vw,2.5rem)] font-bold leading-tight tracking-tight text-[#F7F8FA]">
              Up and running in three steps
            </h2>
            <p className="mt-4 text-base leading-relaxed text-[#A1A7B3]">
              Start locally with <span className="font-mono text-[#E5E7EB]">uv</span>, run the hardened Chainguard container, or deploy ARM64 builds straight to K3s on an Orange Pi.
            </p>
          </div>

          <div
            role="tablist"
            aria-label="Deployment method"
            className="inline-flex items-center gap-1 self-start rounded-lg border border-white/[0.08] bg-[#121418] p-1"
          >
            {MODES.map((m) => {
              const active = mode === m;
              return (
                <button
                  key={m}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setMode(m)}
                  className={`h-9 rounded-md px-3.5 text-xs font-medium whitespace-nowrap shrink-0 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336] ${
                    active
                      ? 'bg-[#F2F3F5] text-[#0B0C0E]'
                      : 'text-[#9CA3AF] hover:text-white'
                  }`}
                >
                  {SETUP_GUIDES[m].label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Numbered Steps */}
          <div className="lg:col-span-8 space-y-6">
            {guide.steps.map((step) => (
              <div
                key={`${mode}-${step.number}`}
                className="rounded-xl border border-white/[0.08] bg-[#121418] p-6"
              >
                <div className="flex items-baseline gap-3">
                  <span className="font-mono text-xs font-medium text-[#D94336] tabular-nums">
                    {step.number}.
                  </span>
                  <h3 className="font-display text-lg font-semibold text-[#F7F8FA]">
                    {step.title}
                  </h3>
                </div>
                <p className="mt-2 text-sm leading-relaxed text-[#A1A7B3]">
                  {step.detail}
                </p>
                {step.code && (
                  <CodeBlock
                    id={`${mode}-${step.number}`}
                    code={step.code}
                    label={step.filename ?? 'shell'}
                    copiedId={copiedId}
                    onCopy={handleCopy}
                  />
                )}
              </div>
            ))}
          </div>

          {/* Environment & Requirements Sidebar */}
          <aside className="lg:col-span-4 space-y-6">
            <div className="rounded-xl border border-white/[0.08] bg-[#121418] p-6">
              <h3 className="font-display text-base font-semibold text-[#F7F8FA]">
                Prerequisites
              </h3>
              <ul className="mt-4 space-y-2.5 text-sm text-[#A1A7B3]">
                {guide.requirements.map((req) => (
                  <li key={req} className="border-b border-white/[0.05] pb-2.5 last:border-b-0 last:pb-0">
                    {req}
                  </li>
                ))}
              </ul>
              <p className="mt-5 pt-4 border-t border-white/[0.06] text-xs leading-relaxed text-[#8E95A2]">
                {guide.note}
              </p>
            </div>

            <div className="rounded-xl border border-white/[0.08] bg-[#121418] p-6">
              <h3 className="font-display text-base font-semibold text-[#F7F8FA]">
                Default .env.example
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[#8E95A2]">
                Register your bot token with @BotFather before first boot. Keep .env out of version control.
              </p>
              <CodeBlock
                id="env-example"
                code={ENV_EXAMPLE}
                label=".env.example"
                copiedId={copiedId}
                onCopy={handleCopy}
              />
            </div>

            <div className="rounded-xl border border-white/[0.08] bg-[#121418] p-6">
              <h3 className="font-display text-base font-semibold text-[#F7F8FA]">
                Security checks & tests
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#A1A7B3]">
                The Makefile ships with <span className="font-mono text-[#E5E7EB]">ruff</span>, <span className="font-mono text-[#E5E7EB]">bandit</span>, <span className="font-mono text-[#E5E7EB]">pytest</span>, and <span className="font-mono text-[#E5E7EB]">grype</span> container scanning.
              </p>
              <a
                href={REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-5 inline-flex items-center gap-1.5 text-sm font-medium text-[#F2F3F5] hover:text-[#D94336] transition-colors"
              >
                Read full repository docs
                <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </aside>
        </div>
      </div>
    </section>
  );
}
