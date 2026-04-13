import type { VendorProfile } from '../../types';

interface Props {
  vendor?: VendorProfile;
}

export default function VendorCard({ vendor }: Props) {
  if (!vendor) {
    return (
      <div className="rounded-lg border border-dashed border-slate-600/50 bg-slate-800/30 p-5 text-center">
        <p className="text-slate-500 text-sm">No vendor data yet. Chat with the agent to gather intelligence.</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-slate-700/50 bg-surface-raised p-4 space-y-3 animate-fade-in">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-white">{vendor.name}</h3>
          <p className="text-[11px] text-slate-400 mt-0.5">{vendor.vendor} | {vendor.category}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {vendor.confidence_score !== undefined && vendor.confidence_score > 0 && (
            <span className={`text-[10px] px-2 py-0.5 rounded-md border ${
              vendor.confidence_score >= 0.7 ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' :
              vendor.confidence_score >= 0.4 ? 'bg-amber-500/10 text-amber-400 border-amber-500/20' :
              'bg-red-500/10 text-red-400 border-red-500/20'
            }`}>
              {Math.round(vendor.confidence_score * 100)}% confidence
            </span>
          )}
          {vendor.price && (
            <span className="text-sm font-semibold text-white">${vendor.price.toLocaleString()}</span>
          )}
        </div>
      </div>

      {/* Specs */}
      {Object.keys(vendor.specs).length > 0 && (
        <div>
          <h4 className="text-[10px] font-medium text-slate-500 uppercase tracking-wider mb-1.5">Specifications</h4>
          <div className="grid grid-cols-2 gap-x-4 gap-y-0.5">
            {Object.entries(vendor.specs).map(([key, val]) => (
              <div key={key} className="text-xs py-0.5">
                <span className="text-slate-500">{key}:</span>{' '}
                <span className="text-slate-300">{val}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Reviews */}
      {vendor.review_summary && (
        <div className="space-y-1">
          <p className="text-xs text-amber-400/80">{vendor.review_summary}</p>
        </div>
      )}

      {/* Pros & Cons */}
      <div className="grid grid-cols-2 gap-3">
        {vendor.pros.length > 0 && (
          <div>
            <h4 className="text-[10px] font-medium text-emerald-400/70 uppercase tracking-wider mb-1">Strengths</h4>
            <ul className="space-y-0.5">
              {vendor.pros.map((p, i) => (
                <li key={i} className="text-xs text-slate-300">+ {p}</li>
              ))}
            </ul>
          </div>
        )}
        {vendor.cons.length > 0 && (
          <div>
            <h4 className="text-[10px] font-medium text-red-400/70 uppercase tracking-wider mb-1">Weaknesses</h4>
            <ul className="space-y-0.5">
              {vendor.cons.map((c, i) => (
                <li key={i} className="text-xs text-slate-300">- {c}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="text-[10px] text-slate-600 pt-1 border-t border-slate-700/30">
        Source: {vendor.source}{vendor.sources_count ? ` (${vendor.sources_count} sources)` : ''}
      </div>
    </div>
  );
}
