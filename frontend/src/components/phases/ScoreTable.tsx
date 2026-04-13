import type { ScoringResult } from '../../types';

interface Props {
  scoringResult?: ScoringResult;
}

export default function ScoreTable({ scoringResult }: Props) {
  if (!scoringResult) {
    return (
      <div className="rounded-xl border border-dashed border-gray-700 bg-gray-800/30 p-6 text-center">
        <p className="text-gray-500 text-sm">No scoring data yet. Continue to generate scores.</p>
      </div>
    );
  }

  const { criteria, vendor_scores } = scoringResult;

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Summary */}
      <div className="rounded-xl border border-primary/30 bg-primary/10 p-4">
        <p className="text-sm text-white font-medium">{scoringResult.summary}</p>
      </div>

      {/* Matrix table */}
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-gray-700">
              <th className="text-left py-2 px-3 text-gray-400 font-medium">Criterion</th>
              <th className="text-center py-2 px-2 text-gray-400 font-medium">Weight</th>
              {vendor_scores.map(vs => (
                <th key={vs.vendor_id} className="text-center py-2 px-3 text-gray-300 font-medium">
                  {vs.vendor_name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {criteria.map(c => (
              <tr key={c.name} className="border-b border-gray-800">
                <td className="py-2 px-3 text-gray-300">{c.name}</td>
                <td className="text-center py-2 px-2 text-gray-500">{(c.weight * 100).toFixed(0)}%</td>
                {vendor_scores.map(vs => {
                  const score = vs.criterion_scores[c.name] || 0;
                  const isHighest = vendor_scores.every(other =>
                    (other.criterion_scores[c.name] || 0) <= score
                  );
                  return (
                    <td
                      key={vs.vendor_id}
                      className={`text-center py-2 px-3 ${isHighest ? 'text-green-400 font-bold' : 'text-gray-300'}`}
                    >
                      {score.toFixed(1)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-gray-600">
              <td className="py-2 px-3 text-white font-bold">TOTAL</td>
              <td></td>
              {vendor_scores.map(vs => (
                <td
                  key={vs.vendor_id}
                  className={`text-center py-2 px-3 font-bold ${vs.rank === 1 ? 'text-green-400' : 'text-gray-300'}`}
                >
                  {vs.weighted_total.toFixed(2)}
                  {vs.rank === 1 && ' \u{1F3C6}'}
                </td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>

      {/* Rankings */}
      <div className="space-y-2">
        {vendor_scores.map(vs => (
          <div
            key={vs.vendor_id}
            className={`flex items-center gap-3 p-3 rounded-lg ${vs.rank === 1 ? 'bg-green-500/10 border border-green-500/30' : 'bg-gray-800/40'}`}
          >
            <span className={`text-lg font-bold ${vs.rank === 1 ? 'text-green-400' : 'text-gray-500'}`}>
              #{vs.rank}
            </span>
            <div className="flex-1">
              <p className="text-sm font-medium text-white">{vs.vendor_name}</p>
              <p className="text-xs text-gray-400">
                Score: {vs.weighted_total.toFixed(2)}/10
                {vs.strengths.length > 0 && ` | Strengths: ${vs.strengths.join(', ')}`}
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
