import React, { useEffect, useRef, useState } from 'react';
import { formatDollars } from './purchaseForm.js';

const choices = ['Checking', 'Monthly budget', 'Both', 'Neither'];

function WhatIfReveal({ original, round, guess }) {
  const heading = useRef(null);
  const correct = guess === round.answer;

  useEffect(() => heading.current.focus(), []);

  return (
    <>
      <div className={correct ? 'confirmation celebrate' : 'confirmation'}>
        {correct && (
          <span className="celebration-ring" aria-hidden="true">
            <span className="celebration-check">✓</span>
          </span>
        )}
        <div>
          <h3 ref={heading} tabIndex={-1}>
            {correct ? 'Correct!' : `You guessed ${guess}.`} Answer: {round.answer}.
          </h3>
          {original.status === 'exceeds_budget' && (
            <p>Your original purchase result was already over at least one limit.</p>
          )}
        </div>
      </div>
      <div className="what-if-comparison">
        <table className="what-if-balances">
          <caption>Balances after buying {original.item}</caption>
          <thead>
            <tr><th scope="col">Limit</th><th scope="col">Original</th><th scope="col">With surprise</th></tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Checking</th>
              <td>{formatDollars(original.checking_after_purchase)}</td>
              <td>{formatDollars(round.checking_after_purchase)}</td>
            </tr>
            <tr>
              <th scope="row">Monthly budget</th>
              <td>{formatDollars(original.monthly_after_purchase)}</td>
              <td>{formatDollars(round.monthly_after_purchase)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      {round.goal && (
        <p>
          With the surprise, you could put {formatDollars(round.goal.contribution_before_purchase)} toward your goal
          if you wait, or {formatDollars(round.goal.contribution_after_purchase)} if you buy.
        </p>
      )}
    </>
  );
}

export default function WhatIfGame({ result, evaluation }) {
  const dialog = useRef(null);
  const activeRequest = useRef(null);
  const [round, setRound] = useState(null);
  const [guess, setGuess] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => () => activeRequest.current?.abort(), []);

  async function drawExpense() {
    if (activeRequest.current) return;
    const controller = new AbortController();
    activeRequest.current = controller;
    setLoading(true);
    setError('');

    try {
      const response = await fetch('/api/what-if', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(evaluation),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error('What If unavailable');
      const reply = await response.json();
      if (!controller.signal.aborted) setRound(reply);
    } catch {
      if (!controller.signal.aborted) setError('WorthIt couldn’t load the round. Try again.');
    } finally {
      if (!controller.signal.aborted) setLoading(false);
      activeRequest.current = null;
    }
  }

  function openGame() {
    dialog.current.showModal();
    // Keep the draw and answer if the player closes and reopens this result.
    if (!round) drawExpense();
  }

  return (
    <>
      <button className="secondary" type="button" onClick={openGame}>Play What If</button>
      <dialog className="account-dialog what-if-dialog" ref={dialog} aria-labelledby="what-if-title">
        <div className="account-header">
          <h2 id="what-if-title">What If</h2>
          <button className="secondary" type="button" onClick={() => dialog.current.close()}>Close</button>
        </div>
        <div className="what-if-body">
          {loading && <p role="status">Drawing a surprise expense…</p>}
          {error && (
            <div>
              <p className="field-error" role="alert">{error}</p>
              <button className="secondary" type="button" onClick={drawExpense}>Try again</button>
            </div>
          )}
          {round && (
            <>
              <p className="what-if-expense"><strong>{round.expense}</strong><span>{formatDollars(round.cost)}</span></p>
              {guess ? <WhatIfReveal original={result} round={round} guess={guess} /> : (
                <>
                  <p>Imagine paying this expense and buying {result.item} for {formatDollars(result.price)} from checking this month.</p>
                  <h3>Which limit would you go over?</h3>
                  <div className="result-buttons" role="group" aria-label="Guess which limit">
                    {choices.map((answer) => (
                      <button className="secondary" key={answer} type="button" onClick={() => setGuess(answer)}>{answer}</button>
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </dialog>
    </>
  );
}
