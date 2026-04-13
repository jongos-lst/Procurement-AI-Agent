import type { VendorProfile } from '../../types';

interface Props {
  vendor?: VendorProfile;
}

export default function VendorCard({ vendor }: Props) {
  if (!vendor) {
    return (
      <div className="rounded-xl border border-dashed border-gray-700 bg-gray-800/30 p-6 text-center">
        <p className="text-gray-500 text-sm">No vendor data yet. Chat with the agent to gather intelligence.</p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-gray-700 bg-gray-800/40 p-5 space-y-4 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-white">{vendor.name}</h3>
          <p className="text-xs text-gray-400">{vendor.vendor} | {vendor.category}</p>
        </div>
        {vendor.price && (
          <span className="text-lg font-bold text-primary-light">${vendor.price.toLocaleString()}</span>
        )}
      </div>

      {/* Specs */}
      {Object.keys(vendor.specs).length > 0 && (
        <div>
          <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">Specifications</h4>
          <div className="grid grid-cols-2 gap-1">
            {Object.entries(vendor.specs).map(([key, val]) => (
              <div key={key} className="text-xs">
                <span className="text-gray-500">{key}:</span>{' '}
                <span className="text-gray-300">{val}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Pros & Cons */}
      <div className="grid grid-cols-2 gap-4">
        {vendor.pros.length > 0 && (
          <div>
            <h4 className="text-xs font-bold text-green-400 uppercase tracking-wider mb-1">Strengths</h4>
            <ul className="space-y-0.5">
              {vendor.pros.map((p, i) => (
                <li key={i} className="text-xs text-gray-300">+ {p}</li>
              ))}
            </ul>
          </div>
        )}
        {vendor.cons.length > 0 && (
          <div>
            <h4 className="text-xs font-bold text-red-400 uppercase tracking-wider mb-1">Weaknesses</h4>
            <ul className="space-y-0.5">
              {vendor.cons.map((c, i) => (
                <li key={i} className="text-xs text-gray-300">- {c}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="text-[10px] text-gray-600">Source: {vendor.source}</div>
    </div>
  );
}
