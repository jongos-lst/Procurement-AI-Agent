import { PHASE_CONFIG } from '../../config/PhaseConfig';
import type { Message, Phase, ComparisonState, ProgressEntry } from '../../types';
import RichMarkdown from '../shared/RichMarkdown';
import ProgressLog from '../shared/ProgressLog';
import VendorCard from '../phases/VendorCard';
import ScoreTable from '../phases/ScoreTable';
import ReviewPanel from '../phases/ReviewPanel';
import ExportButton from '../phases/ExportButton';
import InputBar from '../chat/InputBar';

interface Props {
    comparison: ComparisonState;
    messages: Message[];
    isStreaming: boolean;
    progressLog: ProgressEntry[];
    onNext: (message: string) => void;
    onBack: (targetPhase: Phase) => void;
    sessionId: string;
    approveAndGenerate: () => void;
}

export default function WizardContainer({ comparison, messages, isStreaming, progressLog, onNext, onBack, sessionId, approveAndGenerate }: Props) {
    const currentPhase = comparison.phase;
    const config = PHASE_CONFIG[currentPhase];

    const getPreviousPhase = (): Phase | null => {
        switch (currentPhase) {
            case 'intelligence': return 'define';
            case 'scoring': return 'intelligence';
            case 'review': return 'scoring';
            case 'generation': return 'review';
            case 'complete': return 'review';
            default: return null;
        }
    };

    const getNextPhase = (): Phase | null => {
        switch (currentPhase) {
            case 'define': return 'intelligence';
            case 'intelligence': return 'scoring';
            case 'scoring': return 'review';
            case 'review': return 'generation';
            default: return null;
        }
    };

    const prevPhase = getPreviousPhase();
    const nextPhase = getNextPhase();
    const nextPhaseLabel = nextPhase ? PHASE_CONFIG[nextPhase].label : null;

    const agentInsight = messages.slice().reverse().find(m => m.role === 'assistant')?.content || '';

    const canContinue = (() => {
        if (isStreaming) return false;
        if (!nextPhase) return false;
        switch (currentPhase) {
            case 'intelligence':
                return !!(comparison.vendors && comparison.vendors.length > 0);
            case 'scoring':
                return !!comparison.scoringResult;
            case 'review':
                return !!comparison.scoringResult;
            default:
                return true;
        }
    })();

    const handleNextClick = () => {
        if (currentPhase === 'review') {
            approveAndGenerate();
            return;
        }
        if (nextPhase) {
            onBack(nextPhase);
        }
    };

    const hasVendors = comparison.vendors && comparison.vendors.length > 0;
    const hasScoring = !!comparison.scoringResult;
    const hasStructuredData = (
        (currentPhase === 'intelligence' && hasVendors) ||
        (currentPhase === 'scoring' && hasScoring) ||
        currentPhase === 'review'
    );

    return (
        <div className="flex flex-col h-full overflow-hidden animate-fade-in">
            {/* Header */}
            <div className="px-6 py-4 border-b border-slate-700/50 bg-surface-raised flex items-center gap-3">
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center text-sm font-medium text-white ${config?.bgAccentClass || 'bg-slate-600'}`}>
                    {config?.icon || ''}
                </div>
                <div className="flex-1">
                    <h2 className="text-sm font-semibold text-white">{config?.label || 'Processing...'}</h2>
                    <p className="text-xs text-slate-400">{config?.description || ''}</p>
                </div>
                {isStreaming && (
                    <div className="flex items-center gap-2 px-2.5 py-1 rounded-md bg-slate-700/50 border border-slate-600/40">
                        <span className="w-1.5 h-1.5 rounded-full bg-blue-400 animate-pulse" />
                        <span className="text-[11px] text-slate-400">Analyzing</span>
                    </div>
                )}
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto chat-scroll">
                {hasStructuredData ? (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-0 min-h-full">
                        {/* Left: Structured Data */}
                        <div className="p-5 border-r border-slate-700/30 overflow-y-auto">
                            <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-4">
                                {currentPhase === 'intelligence' && 'Vendor Profiles'}
                                {currentPhase === 'scoring' && 'Scoring Matrix'}
                                {currentPhase === 'review' && 'Comparison Summary'}
                            </div>

                            {currentPhase === 'intelligence' && comparison.vendors && (
                                <div className="space-y-3">
                                    {comparison.vendors.map(vendor => (
                                        <VendorCard key={vendor.id} vendor={vendor} />
                                    ))}
                                </div>
                            )}
                            {currentPhase === 'scoring' && (
                                <ScoreTable scoringResult={comparison.scoringResult} />
                            )}
                            {currentPhase === 'review' && (
                                <ReviewPanel comparison={comparison} />
                            )}
                        </div>

                        {/* Right: Progress Log (during streaming) / Agent Analysis (after) */}
                        <div className="p-5 overflow-y-auto">
                            {isStreaming && progressLog.length > 0 ? (
                                <>
                                    <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-4">
                                        Progress
                                    </div>
                                    <ProgressLog entries={progressLog} isStreaming={isStreaming} />
                                </>
                            ) : isStreaming && !agentInsight ? (
                                <>
                                    <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-4">
                                        Progress
                                    </div>
                                    <div className="flex items-center gap-2 py-6">
                                        <div className="flex gap-1">
                                            <span className="w-1.5 h-1.5 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                                            <span className="w-1.5 h-1.5 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                                            <span className="w-1.5 h-1.5 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                                        </div>
                                        <span className="text-xs text-slate-500">Processing...</span>
                                    </div>
                                </>
                            ) : agentInsight ? (
                                <>
                                    <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-4">
                                        Agent Analysis
                                    </div>
                                    <RichMarkdown content={agentInsight} phase={currentPhase} />
                                </>
                            ) : (
                                <>
                                    <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-4">
                                        Agent Analysis
                                    </div>
                                    <p className="text-sm text-slate-500 py-4">
                                        Use the chat below or click {nextPhaseLabel ? `"Continue to ${nextPhaseLabel}"` : '"Continue"'} to generate the agent's analysis.
                                    </p>
                                </>
                            )}
                        </div>
                    </div>
                ) : (
                    <div className="p-6 space-y-6">
                        {(currentPhase === 'generation' || currentPhase === 'complete') && (
                            <div className="flex justify-center">
                                <div className="w-full max-w-md flex flex-col items-center justify-center gap-5 animate-fade-in py-8">
                                    <div className="text-center space-y-1.5">
                                        <div className={`w-12 h-12 rounded-full mx-auto flex items-center justify-center ${
                                            currentPhase === 'complete' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-blue-500/15 text-blue-400'
                                        }`}>
                                            {currentPhase === 'complete' ? (
                                                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}>
                                                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                                                </svg>
                                            ) : (
                                                <svg className="w-6 h-6 animate-spin" fill="none" viewBox="0 0 24 24">
                                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                                                </svg>
                                            )}
                                        </div>
                                        <h3 className="text-base font-semibold text-white">
                                            {currentPhase === 'complete' ? 'Report Complete' : 'Generating Report...'}
                                        </h3>
                                        <p className="text-sm text-slate-400">
                                            {currentPhase === 'complete'
                                                ? 'Your vendor comparison report is ready.'
                                                : 'Creating your PowerPoint report...'}
                                        </p>
                                    </div>
                                    <ExportButton sessionId={sessionId} ready={currentPhase === 'complete'} />
                                </div>
                            </div>
                        )}

                        {(agentInsight || isStreaming) && (
                            <div className="max-w-3xl mx-auto">
                                <div className="rounded-lg border border-slate-700/50 bg-surface-raised p-5">
                                    {isStreaming && progressLog.length > 0 ? (
                                        <>
                                            <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-3">
                                                Progress
                                            </div>
                                            <ProgressLog entries={progressLog} isStreaming={isStreaming} />
                                        </>
                                    ) : isStreaming && !agentInsight ? (
                                        <>
                                            <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-3">
                                                Progress
                                            </div>
                                            <div className="flex items-center gap-2">
                                                <div className="flex gap-1">
                                                    <span className="w-1.5 h-1.5 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                                                    <span className="w-1.5 h-1.5 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                                                    <span className="w-1.5 h-1.5 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                                                </div>
                                                <span className="text-xs text-slate-500">Generating analysis...</span>
                                            </div>
                                        </>
                                    ) : (
                                        <>
                                            <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wider mb-3">
                                                Agent Analysis
                                            </div>
                                            <RichMarkdown content={agentInsight} phase={currentPhase} />
                                        </>
                                    )}
                                </div>
                            </div>
                        )}
                    </div>
                )}
            </div>

            {/* Footer */}
            <div className="border-t border-slate-700/50 bg-surface-raised">
                <InputBar
                    onSend={onNext}
                    disabled={isStreaming || currentPhase === 'complete'}
                    placeholder={config?.placeholder}
                    quickChips={config?.chips}
                />
                <div className="px-6 py-3 flex justify-between items-center border-t border-slate-700/30">
                    <button
                        onClick={() => prevPhase && onBack(prevPhase)}
                        disabled={!prevPhase || isStreaming}
                        className="px-4 py-2 rounded-lg text-sm text-slate-400 bg-slate-800 hover:bg-slate-700 hover:text-slate-200 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                    >
                        Previous
                    </button>

                    {currentPhase !== 'complete' && (
                    <button
                        onClick={handleNextClick}
                        disabled={!canContinue}
                        className="px-5 py-2 rounded-lg text-sm font-medium text-white bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                    >
                        {isStreaming ? 'Processing...' : nextPhaseLabel ? `Continue to ${nextPhaseLabel}` : 'Generate Report'}
                    </button>
                    )}
                </div>
            </div>
        </div>
    );
}
