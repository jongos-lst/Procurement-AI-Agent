import { PHASE_CONFIG } from '../../config/PhaseConfig';
import type { Message, Phase, ComparisonState } from '../../types';
import RichMarkdown from '../shared/RichMarkdown';
import VendorCard from '../phases/VendorCard';
import ScoreTable from '../phases/ScoreTable';
import ReviewPanel from '../phases/ReviewPanel';
import ExportButton from '../phases/ExportButton';
import InputBar from '../chat/InputBar';

interface Props {
    comparison: ComparisonState;
    messages: Message[];
    isStreaming: boolean;
    onNext: (message: string) => void;
    onBack: (targetPhase: Phase) => void;
    sessionId: string;
    approveAndGenerate: () => void;
}

export default function WizardContainer({ comparison, messages, isStreaming, onNext, onBack, sessionId, approveAndGenerate }: Props) {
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
        <div className="flex flex-col h-full bg-gray-900/50 backdrop-blur-md overflow-hidden animate-fade-in relative z-10 mx-auto max-w-7xl w-full border-x border-gray-800 shadow-2xl">
            {/* Header */}
            <div
                className="px-8 py-5 border-b border-gray-800 bg-gray-900 shadow-sm flex items-center gap-4 transition-all duration-500"
                style={{ borderLeft: `4px solid var(--color-phase-${currentPhase})` }}
            >
                <span className="text-3xl bg-gray-800 p-3 rounded-xl shadow-inner">{config?.icon || '\u{1F4DD}'}</span>
                <div className="flex-1">
                    <h2 className="text-xl font-bold text-white tracking-wide">{config?.label || 'Processing...'}</h2>
                    <p className="text-sm text-gray-400 mt-0.5">{config?.description || ''}</p>
                </div>
                {isStreaming && (
                    <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-gray-800 border border-gray-700">
                        <span className="w-2 h-2 rounded-full animate-pulse" style={{ backgroundColor: `var(--color-phase-${currentPhase})` }} />
                        <span className="text-xs text-gray-400">Analyzing...</span>
                    </div>
                )}
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto chat-scroll">
                {hasStructuredData ? (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-0 min-h-full">
                        {/* Left: Structured Data */}
                        <div className="p-6 border-r border-gray-800/50 overflow-y-auto">
                            <div className="text-xs font-bold text-gray-500 uppercase tracking-widest mb-4 flex items-center gap-2">
                                <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: `var(--color-phase-${currentPhase})` }} />
                                {currentPhase === 'intelligence' && 'Vendor Profiles'}
                                {currentPhase === 'scoring' && 'Scoring Matrix'}
                                {currentPhase === 'review' && 'Comparison Summary'}
                            </div>

                            {currentPhase === 'intelligence' && comparison.vendors && (
                                <div className="space-y-4">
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

                        {/* Right: Agent Analysis */}
                        <div className="p-6 overflow-y-auto bg-gray-900/30">
                            <div className="text-xs font-bold text-gray-500 uppercase tracking-widest mb-4 flex items-center gap-2">
                                <span className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: `var(--color-phase-${currentPhase})` }} />
                                Agent Analysis
                            </div>
                            {isStreaming && !agentInsight ? (
                                <div className="flex items-center gap-3 py-8">
                                    <div className="flex gap-1">
                                        <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                                        <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                                        <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                                    </div>
                                    <span className="text-sm text-gray-500">Generating analysis...</span>
                                </div>
                            ) : agentInsight ? (
                                <RichMarkdown content={agentInsight} phase={currentPhase} />
                            ) : (
                                <p className="text-sm text-gray-500 py-4">
                                    Use the chat below or click {nextPhaseLabel ? `"Continue to ${nextPhaseLabel}"` : '"Continue"'} to generate the agent&apos;s analysis.
                                </p>
                            )}
                        </div>
                    </div>
                ) : (
                    <div className="p-8 space-y-8">
                        {(currentPhase === 'generation' || currentPhase === 'complete') && (
                            <div className="flex justify-center">
                                <div className="w-full max-w-lg flex flex-col items-center justify-center gap-6 animate-fade-in py-8">
                                    <div className="text-center space-y-2">
                                        <div className="text-5xl">{currentPhase === 'complete' ? '\u2705' : '\u{1F4CA}'}</div>
                                        <h3 className="text-lg font-bold text-white">
                                            {currentPhase === 'complete' ? 'Report Complete' : 'Generating Report...'}
                                        </h3>
                                        <p className="text-sm text-gray-400">
                                            {currentPhase === 'complete'
                                                ? 'Your vendor comparison report is ready. Download it below.'
                                                : 'Creating your PowerPoint report...'}
                                        </p>
                                    </div>
                                    <ExportButton sessionId={sessionId} ready={currentPhase === 'complete' || currentPhase === 'generation'} />
                                </div>
                            </div>
                        )}

                        {(agentInsight || isStreaming) && (
                            <div className="max-w-3xl mx-auto">
                                <div className="text-xs font-bold text-gray-500 uppercase tracking-widest mb-4 flex items-center gap-2">
                                    <span className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: `var(--color-phase-${currentPhase})` }} />
                                    Agent Analysis
                                </div>
                                <div className="rounded-2xl border border-gray-700/40 bg-gray-800/20 p-6">
                                    {isStreaming && !agentInsight ? (
                                        <div className="flex items-center gap-3">
                                            <div className="flex gap-1">
                                                <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                                                <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                                                <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                                            </div>
                                            <span className="text-sm text-gray-500">Generating analysis...</span>
                                        </div>
                                    ) : (
                                        <RichMarkdown content={agentInsight} phase={currentPhase} />
                                    )}
                                </div>
                            </div>
                        )}
                    </div>
                )}
            </div>

            {/* Footer */}
            <div className="border-t border-gray-800 bg-gray-900 shadow-lg">
                <InputBar
                    onSend={onNext}
                    disabled={isStreaming || currentPhase === 'complete'}
                    placeholder={config?.placeholder}
                    quickChips={config?.chips}
                />
                <div className="px-8 py-4 bg-gray-950/50 flex justify-between items-center">
                    <button
                        onClick={() => prevPhase && onBack(prevPhase)}
                        disabled={!prevPhase || isStreaming}
                        className="px-6 py-2.5 rounded-lg font-medium text-sm text-gray-300 bg-gray-800 hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors focus:ring-2 focus:ring-gray-600 outline-none"
                    >
                        Previous Step
                    </button>

                    {currentPhase !== 'complete' && (
                    <button
                        onClick={handleNextClick}
                        disabled={!canContinue}
                        className="px-8 py-2.5 rounded-lg font-semibold text-sm text-white shadow-md disabled:opacity-50 disabled:cursor-not-allowed transition-all hover:-translate-y-0.5 focus:ring-2 outline-none"
                        style={{ backgroundColor: `var(--color-phase-${currentPhase})`, boxShadow: `0 4px 20px -5px var(--color-phase-${currentPhase})` }}
                    >
                        {isStreaming ? 'Processing...' : nextPhaseLabel ? `Continue to ${nextPhaseLabel}` : 'Generate Report'}
                    </button>
                    )}
                </div>
            </div>
        </div>
    );
}
