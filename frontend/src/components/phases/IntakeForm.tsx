import { useState } from 'react';
import type { ComparisonContext } from '../../types';

interface Props {
  onSubmit: (context: ComparisonContext) => void;
  isSubmitting: boolean;
  initialData?: ComparisonContext;
}

export default function IntakeForm({ onSubmit, isSubmitting, initialData }: Props) {
  const [form, setForm] = useState<ComparisonContext>({
    comparison_title: initialData?.comparison_title || '',
    category: initialData?.category || '',
    use_case: initialData?.use_case || '',
    budget_range: initialData?.budget_range || '',
    priorities: initialData?.priorities || [],
    timeline: initialData?.timeline || '',
    environment: initialData?.environment || '',
    current_solution: initialData?.current_solution || '',
    vendor_names: initialData?.vendor_names || [],
  });
  const [priorityInput, setPriorityInput] = useState('');
  const [vendorInput, setVendorInput] = useState('');

  const addPriority = () => {
    if (priorityInput.trim()) {
      setForm(prev => ({ ...prev, priorities: [...(prev.priorities || []), priorityInput.trim()] }));
      setPriorityInput('');
    }
  };

  const removePriority = (index: number) => {
    setForm(prev => ({ ...prev, priorities: (prev.priorities || []).filter((_, i) => i !== index) }));
  };

  const addVendor = () => {
    if (vendorInput.trim()) {
      setForm(prev => ({ ...prev, vendor_names: [...(prev.vendor_names || []), vendorInput.trim()] }));
      setVendorInput('');
    }
  };

  const removeVendor = (index: number) => {
    setForm(prev => ({ ...prev, vendor_names: (prev.vendor_names || []).filter((_, i) => i !== index) }));
  };

  const canSubmit = form.category && form.use_case && (form.priorities || []).length > 0;

  return (
    <div className="flex-1 overflow-y-auto chat-scroll">
      <div className="max-w-2xl mx-auto p-8 space-y-8 animate-fade-in">
        <div className="text-center space-y-2">
          <h1 className="text-3xl font-bold text-white">Vendor Comparison</h1>
          <p className="text-gray-400">Define what you want to compare to get started.</p>
        </div>

        <div className="space-y-6">
          {/* Title */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Comparison Title</label>
            <input
              type="text"
              value={form.comparison_title || ''}
              onChange={e => setForm(prev => ({ ...prev, comparison_title: e.target.value }))}
              placeholder="e.g. Laptop Fleet Evaluation 2026"
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none"
            />
          </div>

          {/* Category (required) */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              Category <span className="text-red-400">*</span>
            </label>
            <input
              type="text"
              value={form.category || ''}
              onChange={e => setForm(prev => ({ ...prev, category: e.target.value }))}
              placeholder="e.g. Rugged Laptops, Cloud Providers, CRM Tools"
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none"
            />
          </div>

          {/* Use Case (required) */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              Use Case <span className="text-red-400">*</span>
            </label>
            <textarea
              value={form.use_case || ''}
              onChange={e => setForm(prev => ({ ...prev, use_case: e.target.value }))}
              placeholder="e.g. Field service fleet of 200 units for outdoor inspections"
              rows={2}
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none resize-none"
            />
          </div>

          {/* Priorities (required) */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              Priorities <span className="text-red-400">*</span>
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={priorityInput}
                onChange={e => setPriorityInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addPriority())}
                placeholder="e.g. durability, cost, battery life"
                className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none"
              />
              <button onClick={addPriority} className="px-4 py-2.5 bg-gray-700 text-white rounded-lg hover:bg-gray-600 transition-colors">Add</button>
            </div>
            {(form.priorities || []).length > 0 && (
              <div className="flex flex-wrap gap-2 mt-2">
                {(form.priorities || []).map((p, i) => (
                  <span key={i} className="px-3 py-1 bg-primary/20 text-primary-light rounded-full text-sm flex items-center gap-1.5">
                    {p}
                    <button onClick={() => removePriority(i)} className="text-primary-light/60 hover:text-white">&times;</button>
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Vendors */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Vendors to Compare</label>
            <div className="flex gap-2">
              <input
                type="text"
                value={vendorInput}
                onChange={e => setVendorInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addVendor())}
                placeholder="e.g. Dell Latitude 5440, Lenovo ThinkPad X1"
                className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none"
              />
              <button onClick={addVendor} className="px-4 py-2.5 bg-gray-700 text-white rounded-lg hover:bg-gray-600 transition-colors">Add</button>
            </div>
            {(form.vendor_names || []).length > 0 && (
              <div className="flex flex-wrap gap-2 mt-2">
                {(form.vendor_names || []).map((v, i) => (
                  <span key={i} className="px-3 py-1 bg-purple-500/20 text-purple-300 rounded-full text-sm flex items-center gap-1.5">
                    {v}
                    <button onClick={() => removeVendor(i)} className="text-purple-300/60 hover:text-white">&times;</button>
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Budget */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Budget Range</label>
            <input
              type="text"
              value={form.budget_range || ''}
              onChange={e => setForm(prev => ({ ...prev, budget_range: e.target.value }))}
              placeholder="e.g. $500-$2000 per unit"
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none"
            />
          </div>

          {/* Current Solution */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Current Solution</label>
            <input
              type="text"
              value={form.current_solution || ''}
              onChange={e => setForm(prev => ({ ...prev, current_solution: e.target.value }))}
              placeholder="e.g. Currently using Dell Latitude 5430"
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none"
            />
          </div>

          {/* Submit */}
          <button
            onClick={() => canSubmit && onSubmit(form)}
            disabled={!canSubmit || isSubmitting}
            className="w-full py-3 rounded-xl bg-primary text-white font-semibold text-base hover:bg-primary-light disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg shadow-primary/20"
          >
            {isSubmitting ? 'Processing...' : 'Start Comparison'}
          </button>

          {!canSubmit && (
            <p className="text-xs text-gray-500 text-center">
              Fill in Category, Use Case, and at least one Priority to continue.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
