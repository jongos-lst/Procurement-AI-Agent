import type { ComparisonState } from '../../types';

interface Props {
  comparison: ComparisonState;
}

export default function ReviewPanel({ comparison }: Props) {
  const { comparisonContext, vendors, scoringResult } = comparison;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Context summary */}
      {comparisonContext && (
        <div className="rounded-xl border border-gray-700 bg-gray-800/40 p-4 space-y-2">
          <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Comparison Context</h4>
          {comparisonContext.comparison_title && (
            <p className="text-sm text-white font-medium">{comparisonContext.comparison_title}</p>
          )}
          <div className="grid grid-cols-2 gap-2 text-xs">
            {comparisonContext.category && (
              <div><span className="text-gray-500">Category:</span> <span className="text-gray-300">{comparisonContext.category}</span></div>
            )}
            {comparisonContext.use_case && (
              <div><span className="text-gray-500">Use Case:</span> <span className="text-gray-300">{comparisonContext.use_case}</span></div>
            )}
            {comparisonContext.budget_range && (
              <div><span className="text-gray-500">Budget:</span> <span className="text-gray-300">{comparisonContext.budget_range}</span></div>
            )}
            {comparisonContext.priorities && comparisonContext.priorities.length > 0 && (
              <div><span className="text-gray-500">Priorities:</span> <span className="text-gray-300">{comparisonContext.priorities.join(', ')}</span></div>
            )}
          </div>
        </div>
      )}

      {/* Vendor summaries */}
      {vendors && vendors.length > 0 && (
        <div className="space-y-3">
          <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Vendors ({vendors.length})</h4>
          {vendors.map(v => (
            <div key={v.id} className="flex items-center gap-3 p-3 rounded-lg bg-gray-800/40">
              <div className="flex-1">
                <p className="text-sm font-medium text-white">{v.name}</p>
                <p className="text-xs text-gray-400">
                  {v.price ? `$${v.price.toLocaleString()}` : 'Price TBD'}
                  {v.pros.length > 0 && ` | ${v.pros[0]}`}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Scoring summary */}
      {scoringResult && (
        <div className="rounded-xl border border-green-500/30 bg-green-500/10 p-4 space-y-2">
          <h4 className="text-xs font-bold text-green-400 uppercase tracking-wider">Winner</h4>
          <p className="text-lg font-bold text-white">{scoringResult.winner_name}</p>
          <p className="text-sm text-gray-300">{scoringResult.summary}</p>
        </div>
      )}
    </div>
  );
}
