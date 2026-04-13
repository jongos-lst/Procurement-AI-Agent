import { getExportUrl } from '../../api/client';

interface Props {
  sessionId: string;
  ready: boolean;
}

export default function ExportButton({ sessionId, ready }: Props) {
  if (!ready) {
    return (
      <button disabled className="px-6 py-3 rounded-xl bg-gray-700 text-gray-400 font-medium cursor-not-allowed">
        Report not ready
      </button>
    );
  }

  return (
    <a
      href={getExportUrl(sessionId)}
      download
      className="inline-flex items-center gap-2 px-8 py-3 rounded-xl bg-primary text-white font-semibold hover:bg-primary-light transition-colors shadow-lg shadow-primary/20"
    >
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
      </svg>
      Download Report
    </a>
  );
}
