import type { ProgressEntry } from '../../types';

interface Props {
  entries: ProgressEntry[];
  isStreaming: boolean;
}

const STATUS_ICONS: Record<string, { icon: string; color: string }> = {
  scraping: { icon: '...', color: 'text-blue-400' },
  cached: { icon: '~', color: 'text-slate-400' },
  done: { icon: '+', color: 'text-emerald-400' },
  error: { icon: '!', color: 'text-amber-400' },
  computing: { icon: '...', color: 'text-purple-400' },
};

export default function ProgressLog({ entries, isStreaming }: Props) {
  if (entries.length === 0 && !isStreaming) return null;

  return (
    <div className="space-y-1.5">
      {entries.map((entry, i) => {
        const config = STATUS_ICONS[entry.status] || STATUS_ICONS.scraping;
        return (
          <div key={i} className="flex items-start gap-2 animate-fade-in">
            <span className={`text-xs font-mono w-4 shrink-0 text-right ${config.color}`}>
              {config.icon}
            </span>
            <span className="text-xs text-slate-300 leading-relaxed">
              {entry.message}
            </span>
          </div>
        );
      })}
      {isStreaming && entries.length > 0 && entries[entries.length - 1].status === 'scraping' && (
        <div className="flex items-center gap-2 pl-6">
          <div className="flex gap-1">
            <span className="w-1 h-1 bg-blue-400/60 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
            <span className="w-1 h-1 bg-blue-400/60 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
            <span className="w-1 h-1 bg-blue-400/60 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
          </div>
        </div>
      )}
    </div>
  );
}
