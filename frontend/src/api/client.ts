import type { SSEEvent, ComparisonContext } from '../types';

const API_BASE = import.meta.env.VITE_API_URL || '';

export async function sendMessageStream(
  sessionId: string,
  message: string,
  onToken: (token: string) => void,
  onStateUpdate: (update: SSEEvent) => void,
  onDone: () => void,
  onError: (error: string) => void,
  onProgress?: (event: SSEEvent) => void
): Promise<void> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, message }),
  });

  if (!response.ok) {
    onError(`HTTP ${response.status}: ${response.statusText}`);
    return;
  }

  const reader = response.body?.getReader();
  if (!reader) {
    onError('No response body');
    return;
  }

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const event: SSEEvent = JSON.parse(line.slice(6));
          switch (event.type) {
            case 'token':
              onToken(event.content || '');
              break;
            case 'state_update':
              console.log('[SSE] state_update received:', JSON.stringify({
                phase: event.phase,
                hasVendors: !!event.vendors,
                vendorCount: event.vendors?.length,
                hasScoringResult: !!event.scoring_result,
                hasCriteria: !!event.criteria,
                criteriaWeights: event.criteria?.map((c: { name: string; weight: number }) => `${c.name}:${c.weight}`),
              }));
              onStateUpdate(event);
              break;
            case 'progress':
              onProgress?.(event);
              break;
            case 'done':
              onDone();
              break;
            case 'error':
              onError(event.content || 'Unknown error');
              break;
          }
        } catch {
          // Skip malformed events
        }
      }
    }
  }
}

export async function submitIntake(sessionId: string, context: ComparisonContext) {
  const response = await fetch(`${API_BASE}/api/intake`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, ...context }),
  });
  return response.json();
}

export function getExportUrl(sessionId: string): string {
  return `${API_BASE}/api/comparisons/${sessionId}/export/pptx`;
}

export function getChartUrl(sessionId: string, chartName: string): string {
  return `${API_BASE}/api/charts/${sessionId}/${chartName}`;
}

export async function overridePhase(sessionId: string, targetPhase: string, comparisonApproved?: boolean) {
  const payload: Record<string, unknown> = { session_id: sessionId, target_phase: targetPhase };
  if (comparisonApproved !== undefined) {
    payload.comparison_approved = comparisonApproved;
  }
  const response = await fetch(`${API_BASE}/api/chat/override-phase`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return response.json();
}
