import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { BOT_COMMANDS, type CommandCategory } from '../data/teambot';

const CATEGORIES: CommandCategory[] = ['All', 'Host', 'Room', 'Players'];

export function CommandReference() {
  const [selectedCategory, setSelectedCategory] = useState<CommandCategory>('All');
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const visibleCommands =
    selectedCategory === 'All'
      ? BOT_COMMANDS
      : BOT_COMMANDS.filter((item) => item.category === selectedCategory);

  const handleCopy = async (cmd: string) => {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopiedCmd(cmd);
      window.setTimeout(() => {
        setCopiedCmd((curr) => (curr === cmd ? null : curr));
      }, 1600);
    } catch {
      // Clipboard API unavailable in restricted contexts
    }
  };

  return (
    <section id="commands" className="py-20 lg:py-28 border-b border-white/[0.08]">
      <div className="mx-auto max-w-6xl px-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10">
          <div className="max-w-2xl">
            <p className="text-sm font-medium text-[#D94336] mb-3">Command reference</p>
            <h2 className="font-display text-[clamp(1.75rem,3.2vw,2.5rem)] font-bold leading-tight tracking-tight text-[#F7F8FA]">
              Full room control via slash commands or inline buttons
            </h2>
          </div>

          <div
            role="tablist"
            aria-label="Filter commands by category"
            className="inline-flex items-center gap-1 self-start rounded-lg border border-white/[0.08] bg-[#121418] p-1"
          >
            {CATEGORIES.map((category) => {
              const active = selectedCategory === category;
              return (
                <button
                  key={category}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setSelectedCategory(category)}
                  className={`h-9 rounded-md px-3.5 text-xs font-medium whitespace-nowrap shrink-0 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336] ${
                    active
                      ? 'bg-[#F2F3F5] text-[#0B0C0E]'
                      : 'text-[#9CA3AF] hover:text-white'
                  }`}
                >
                  {category}
                </button>
              );
            })}
          </div>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#121418] overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-white/[0.08] text-xs font-medium text-[#9CA3AF]">
                  <th className="py-3.5 px-6 whitespace-nowrap">Command</th>
                  <th className="py-3.5 px-4 whitespace-nowrap hidden sm:table-cell">Scope</th>
                  <th className="py-3.5 px-6">Action</th>
                  <th className="py-3.5 px-6 text-right whitespace-nowrap">Copy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06] text-sm">
                {visibleCommands.map((item) => {
                  const isCopied = copiedCmd === item.command;
                  return (
                    <tr
                      key={item.command}
                      className="transition-colors duration-150 hover:bg-white/[0.02]"
                    >
                      <td className="py-4 px-6 font-mono text-xs sm:text-sm font-medium text-[#F7F8FA] whitespace-nowrap">
                        {item.syntax}
                      </td>
                      <td className="py-4 px-4 text-xs text-[#8E95A2] whitespace-nowrap hidden sm:table-cell">
                        {item.category}
                      </td>
                      <td className="py-4 px-6 text-[#A1A7B3] leading-relaxed">
                        {item.description}
                      </td>
                      <td className="py-4 px-6 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => handleCopy(item.command)}
                          aria-label={`Copy ${item.command}`}
                          className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium text-[#B5BAC2] hover:bg-white/[0.08] hover:text-white transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D94336]"
                        >
                          {isCopied ? (
                            <>
                              <Check className="h-3.5 w-3.5 text-[#7EB8D4]" aria-hidden="true" />
                              <span className="text-[#7EB8D4]">Copied</span>
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                              <span className="hidden md:inline">Copy</span>
                            </>
                          )}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>
  );
}
