import { useMemo, useCallback } from 'react';
import { useChat } from './hooks/useChat';
import type { Phase } from './types';
import PhaseIndicator from './components/layout/PhaseIndicator';
import IntakeForm from './components/phases/IntakeForm';
import WizardContainer from './components/wizard/WizardContainer';

function App() {
  const sessionId = useMemo(() => crypto.randomUUID(), []);
  const { messages, isStreaming, comparison, progressLog, sendMessage, submitContext, goToPhase, approveAndGenerate } = useChat(sessionId);

  const isDefinePhase = comparison.phase === 'define';

  const handlePhaseClick = useCallback((phase: Phase) => {
    if (isStreaming) return;
    goToPhase(phase);
  }, [isStreaming, goToPhase]);

  return (
    <div className="h-screen flex bg-surface text-slate-200 font-sans">
      {/* Sidebar */}
      <aside className="w-72 bg-surface-raised border-r border-slate-700/50 flex flex-col">
        <div className="p-5 border-b border-slate-700/50">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white text-sm font-semibold">
              P
            </div>
            <div>
              <h1 className="text-sm font-semibold text-white leading-tight">Procurement AI</h1>
              <p className="text-[11px] text-slate-400">Vendor Comparison Agent</p>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto chat-scroll p-5">
          <PhaseIndicator currentPhase={comparison.phase} comparison={comparison} onPhaseClick={handlePhaseClick} />
        </div>
      </aside>

      {/* Main area */}
      <main className="flex-1 flex flex-col bg-surface overflow-hidden">
        {isDefinePhase ? (
          <IntakeForm onSubmit={submitContext} isSubmitting={isStreaming} initialData={comparison.comparisonContext} />
        ) : (
          <WizardContainer
            messages={messages}
            isStreaming={isStreaming}
            progressLog={progressLog}
            onNext={sendMessage}
            onBack={goToPhase}
            comparison={comparison}
            sessionId={sessionId}
            approveAndGenerate={approveAndGenerate}
          />
        )}
      </main>
    </div>
  );
}

export default App;
