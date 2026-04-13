import { useMemo, useCallback } from 'react';
import { useChat } from './hooks/useChat';
import type { Phase } from './types';
import PhaseIndicator from './components/layout/PhaseIndicator';
import IntakeForm from './components/phases/IntakeForm';
import WizardContainer from './components/wizard/WizardContainer';

function App() {
  const sessionId = useMemo(() => crypto.randomUUID(), []);
  const { messages, isStreaming, comparison, sendMessage, submitContext, goToPhase, approveAndGenerate } = useChat(sessionId);

  const isDefinePhase = comparison.phase === 'define';

  const handlePhaseClick = useCallback((phase: Phase) => {
    if (isStreaming) return;
    goToPhase(phase);
  }, [isStreaming, goToPhase]);

  return (
    <div className="h-screen flex bg-gray-950 text-white font-sans">
      {/* Sidebar */}
      <aside className="w-80 bg-gray-900 border-r border-gray-800 flex flex-col shadow-xl z-10 relative">
        <div className="p-6 border-b border-gray-800 bg-gray-900/80 backdrop-blur-md sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded bg-gradient-to-br from-primary-light to-primary flex items-center justify-center text-white font-bold tracking-tighter">
              P
            </div>
            <div>
              <h1 className="text-lg font-bold text-white leading-tight">Procurement</h1>
              <p className="text-xs text-primary-light font-medium tracking-wide uppercase">AI Comparison Agent</p>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto chat-scroll flex flex-col divide-y divide-gray-800/60 p-6">
          <PhaseIndicator currentPhase={comparison.phase} comparison={comparison} onPhaseClick={handlePhaseClick} />
        </div>
      </aside>

      {/* Main area */}
      <main className="flex-1 flex flex-col bg-gray-950 relative overflow-hidden z-0">
        {!isDefinePhase && (
          <div
            className="absolute top-[-20%] right-[-10%] w-[600px] h-[600px] rounded-full blur-[120px] pointer-events-none opacity-20 z-[-1] transition-colors duration-1000"
            style={{ backgroundColor: `var(--color-phase-${comparison.phase})` }}
          />
        )}

        {isDefinePhase ? (
          <IntakeForm onSubmit={submitContext} isSubmitting={isStreaming} initialData={comparison.comparisonContext} />
        ) : (
          <WizardContainer
            messages={messages}
            isStreaming={isStreaming}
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
