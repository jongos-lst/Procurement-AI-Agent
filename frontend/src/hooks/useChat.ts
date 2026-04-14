import { useState, useCallback, useRef, useEffect } from 'react';
import type { Message, ComparisonState, SSEEvent, Phase, ComparisonContext, ProgressEntry } from '../types';
import { sendMessageStream, submitIntake, overridePhase } from '../api/client';

const generateId = () => Math.random().toString(36).substring(2, 15);

export function useChat(sessionId: string) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [progressLog, setProgressLog] = useState<ProgressEntry[]>([]);
  const [comparison, setComparison] = useState<ComparisonState>({
    phase: 'define',
    comparisonApproved: false,
  });
  const streamingContentRef = useRef('');
  const pendingAutoMessageRef = useRef<string | null>(null);

  const handleProgress = useCallback((event: SSEEvent) => {
    if (event.message) {
      const entry: ProgressEntry = {
        vendor: event.vendor,
        status: (event.status as ProgressEntry['status']) || 'scraping',
        message: event.message,
        category: event.category || 'scraping',
        timestamp: Date.now(),
      };
      setProgressLog(prev => [...prev, entry]);
    }
  }, []);

  const handleStateUpdate = useCallback((update: SSEEvent) => {
    console.log('[handleStateUpdate] received:', {
      phase: update.phase,
      vendors: update.vendors?.length,
      scoring: !!update.scoring_result,
      criteria: update.criteria?.length,
    });
    setComparison(prev => {
      const next = {
        ...prev,
        phase: prev.phase,  // Phase changes only via explicit button clicks
        comparisonContext: update.comparison_context ?? prev.comparisonContext,
        vendors: update.vendors ?? prev.vendors,
        scoringResult: update.scoring_result ?? prev.scoringResult,
        criteria: update.criteria ?? prev.criteria,
        comparisonApproved: update.comparison_approved !== undefined ? update.comparison_approved : prev.comparisonApproved,
        pptxPath: update.pptx_path ?? prev.pptxPath,
      };
      console.log('[handleStateUpdate] state after merge:', {
        phase: next.phase,
        vendors: next.vendors?.length,
        scoring: !!next.scoringResult,
        criteria: next.criteria?.length,
      });
      return next;
    });
  }, []);

  const sendMessage = useCallback(async (content: string) => {
    if (isStreaming || !content.trim()) return;

    const userMsg: Message = {
      id: generateId(),
      role: 'user',
      content: content.trim(),
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, userMsg]);

    const assistantId = generateId();
    const assistantMsg: Message = {
      id: assistantId,
      role: 'assistant',
      content: '',
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, assistantMsg]);
    setIsStreaming(true);
    setProgressLog([]);
    streamingContentRef.current = '';

    try {
      await sendMessageStream(
        sessionId,
        content.trim(),
        (token) => {
          streamingContentRef.current += token;
          setMessages(prev =>
            prev.map(m =>
              m.id === assistantId
                ? { ...m, content: streamingContentRef.current }
                : m
            )
          );
        },
        handleStateUpdate,
        () => {
          setIsStreaming(false);
        },
        (error) => {
          setMessages(prev =>
            prev.map(m =>
              m.id === assistantId
                ? { ...m, content: `Error: ${error}` }
                : m
            )
          );
          setIsStreaming(false);
        },
        handleProgress,
      );
    } catch (err) {
      setMessages(prev =>
        prev.map(m =>
          m.id === assistantId
            ? { ...m, content: `Connection error: ${err}` }
            : m
        )
      );
      setIsStreaming(false);
    }
  }, [sessionId, isStreaming, handleStateUpdate]);

  const submitContext = useCallback(async (context: ComparisonContext) => {
    setIsStreaming(true);
    try {
      const result = await submitIntake(sessionId, context);
      if (result.success) {
        const parts: string[] = [];
        if (context.comparison_title) parts.push(`**Title:** ${context.comparison_title}`);
        if (context.category) parts.push(`**Category:** ${context.category}`);
        if (context.use_case) parts.push(`**Use Case:** ${context.use_case}`);
        if (context.priorities?.length) parts.push(`**Priorities:** ${context.priorities.join(', ')}`);
        if (context.budget_range) parts.push(`**Budget:** ${context.budget_range}`);
        if (context.vendor_names?.length) parts.push(`**Vendors:** ${context.vendor_names.join(', ')}`);

        setMessages([
          {
            id: generateId(),
            role: 'user',
            content: `Comparison defined:\n${parts.join('\n')}`,
            timestamp: new Date(),
          },
        ]);

        // Clear stale data when (re-)entering intelligence phase
        setComparison(prev => ({
          ...prev,
          phase: 'intelligence',
          comparisonContext: context,
          vendors: undefined,
          scoringResult: undefined,
          criteria: undefined,
        }));

        // Queue auto-trigger to gather intelligence on the defined vendors
        const vendorList = context.vendor_names?.join(', ') || 'the specified vendors';
        pendingAutoMessageRef.current = `Gather intelligence on ${vendorList}.`;
      }
    } catch (err) {
      setMessages(prev => [...prev, {
        id: generateId(),
        role: 'assistant',
        content: `Error submitting intake: ${err}`,
        timestamp: new Date(),
      }]);
    } finally {
      setIsStreaming(false);
    }
  }, [sessionId]);

  const goToPhase = useCallback(async (targetPhase: Phase) => {
    setIsStreaming(true);
    try {
      const result = await overridePhase(sessionId, targetPhase);
      if (result.status === 'success') {
        const clearScoring = targetPhase === 'intelligence';
        setComparison(prev => ({
          ...prev,
          phase: targetPhase,
          comparisonContext: result.comparison_context || prev.comparisonContext,
          vendors: result.vendors || prev.vendors,
          scoringResult: clearScoring ? undefined : (result.scoring_result || prev.scoringResult),
          criteria: clearScoring ? undefined : (result.criteria || prev.criteria),
          comparisonApproved: result.comparison_approved ?? prev.comparisonApproved,
        }));
        setMessages(prev => [...prev, {
          id: generateId(),
          role: 'assistant',
          content: `Navigated to **${targetPhase}** phase. You can review and edit, then continue when ready.`,
          timestamp: new Date(),
        }]);
      }
    } catch (err) {
      console.error("Error changing phase:", err);
    } finally {
      setIsStreaming(false);
    }
  }, [sessionId]);

  const approveAndGenerate = useCallback(async () => {
    setIsStreaming(true);
    try {
      const result = await overridePhase(sessionId, 'generation', true);
      if (result.status === 'success') {
        setComparison(prev => ({
          ...prev,
          phase: 'generation',
          comparisonApproved: true,
          comparisonContext: result.comparison_context || prev.comparisonContext,
          vendors: result.vendors || prev.vendors,
          scoringResult: result.scoring_result || prev.scoringResult,
        }));
      }

      const assistantId = generateId();
      setMessages(prev => [...prev, {
        id: assistantId,
        role: 'assistant',
        content: '',
        timestamp: new Date(),
      }]);
      streamingContentRef.current = '';

      await sendMessageStream(
        sessionId,
        'Generate the vendor comparison report.',
        (token) => {
          streamingContentRef.current += token;
          setMessages(prev =>
            prev.map(m =>
              m.id === assistantId
                ? { ...m, content: streamingContentRef.current }
                : m
            )
          );
        },
        (update) => {
          handleStateUpdate(update);
          if (update.pptx_path || update.phase === 'complete') {
            setComparison(prev => ({
              ...prev,
              phase: 'complete',
              pptxPath: update.pptx_path || prev.pptxPath,
            }));
          } else if (update.phase === 'review') {
            // Generation failed — backend reverted to review phase
            setComparison(prev => ({
              ...prev,
              phase: 'review',
            }));
          }
        },
        () => { setIsStreaming(false); },
        (error) => {
          setMessages(prev =>
            prev.map(m =>
              m.id === assistantId
                ? { ...m, content: `Error generating report: ${error}` }
                : m
            )
          );
          setIsStreaming(false);
        },
        handleProgress,
      );
    } catch (err) {
      console.error('Error in approveAndGenerate:', err);
      setIsStreaming(false);
    }
  }, [sessionId, handleStateUpdate, handleProgress]);

  // Drain queued auto-messages (e.g., auto-scrape after intake submission)
  useEffect(() => {
    if (!isStreaming && pendingAutoMessageRef.current) {
      const msg = pendingAutoMessageRef.current;
      pendingAutoMessageRef.current = null;
      sendMessage(msg);
    }
  }, [isStreaming, sendMessage]);

  return { messages, isStreaming, comparison, progressLog, sendMessage, submitContext, goToPhase, approveAndGenerate };
}
