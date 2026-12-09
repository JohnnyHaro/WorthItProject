import React, { useEffect, useRef, useState } from 'react';

const unavailableMessage = 'The AI explanation is unavailable right now. Try again in a moment.';

export default function TradeoffExplanation({ evaluation, children }) {
  const [isLoading, setIsLoading] = useState(false);
  const [explanation, setExplanation] = useState('');
  const [error, setError] = useState('');
  const activeRequest = useRef(null);

  useEffect(() => {
    // Cancel the explanation when the user leaves this result.
    return () => activeRequest.current?.abort();
  }, []);

  async function loadExplanation() {
    if (activeRequest.current || explanation) return;
    const controller = new AbortController();
    activeRequest.current = controller;
    setIsLoading(true);
    setError('');

    try {
      const response = await fetch('/api/explain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(evaluation),
        signal: controller.signal,
      });
      const reply = await response.json();
      if (controller.signal.aborted) return;
      if (!response.ok) {
        setError(typeof reply.detail === 'string' ? reply.detail : unavailableMessage);
        return;
      }
      setExplanation(reply.explanation);
    } catch {
      if (!controller.signal.aborted) setError(unavailableMessage);
    } finally {
      if (!controller.signal.aborted) {
        activeRequest.current = null;
        setIsLoading(false);
      }
    }
  }

  return (
    <section className="tradeoff" aria-label="Result tools">
      <div className="result-buttons">
        <button
          className="secondary"
          type="button"
          onClick={loadExplanation}
          disabled={isLoading || Boolean(explanation)}
          aria-describedby="tradeoff-note"
        >
          {isLoading ? 'Explaining…' : 'Explain this trade-off'}
        </button>
        {children}
      </div>
      <p className="tradeoff-note" id="tradeoff-note">Shares a summary of what fits and how savings are affected with OpenAI. Your amounts and names stay on this computer.</p>
      <div className="tradeoff-status" role="status">
        {error && <p className="field-error">{error}</p>}
        {explanation && (
          <>
            <h3>AI explanation</h3>
            <p>{explanation}</p>
          </>
        )}
      </div>
    </section>
  );
}
