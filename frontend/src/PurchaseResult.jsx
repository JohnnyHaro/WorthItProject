import React, { useEffect, useRef } from 'react';
import TradeoffExplanation from './TradeoffExplanation.jsx';
import WhatIfGame from './WhatIfGame.jsx';
import { formatDollars } from './purchaseForm.js';

const LABELS = {
  fits_plan: 'Fits your plan',
  reduces_savings: 'Reduces this month’s savings',
  exceeds_budget: 'Exceeds this month’s budget',
};

const RESULT_MARKS = {
  fits_plan: '✓',
  reduces_savings: '↓',
  exceeds_budget: '!',
};

function Amount({ label, amount }) {
  return (
    <div className="amount">
      <dt>{label}</dt>
      <dd>{formatDollars(amount)}</dd>
    </div>
  );
}

function PurchaseDecision({ decision, onDecision, fitsPlan }) {
  const confirmationRef = useRef(null);

  useEffect(() => {
    if (decision) confirmationRef.current?.focus();
  }, [decision]);

  if (!decision) {
    return (
      <div className="decision">
        <h3>What will you do?</h3>
        <div className="decision-buttons">
          {['Buy', 'Wait', 'Skip'].map((choice) => (
            <button key={choice} type="button" className="secondary" onClick={() => onDecision(choice)}>
              {choice}
            </button>
          ))}
        </div>
      </div>
    );
  }

  // Celebrate buying when it fits, or waiting or skipping when it strains the plan.
  const celebrate = fitsPlan ? decision === 'Buy' : decision === 'Wait' || decision === 'Skip';
  let message = 'Your choice is recorded for this scenario.';
  if (celebrate && fitsPlan) {
    message = 'You chose a purchase that fits your plan.';
  } else if (celebrate) {
    message = 'You chose to protect your plan for this month.';
  }

  return (
    <div className="decision">
      <div className={celebrate ? 'confirmation celebrate' : 'confirmation'} role="status" ref={confirmationRef} tabIndex={-1}>
        {celebrate && (
          <span className="celebration-ring" aria-hidden="true">
            <span className="celebration-check">✓</span>
            {[0, 45, 90, 135, 180, 225, 270, 315].map((angle) => (
              <span className="celebration-ray" key={angle} style={{ '--angle': `${angle}deg` }} />
            ))}
          </span>
        )}
        <div>
          <strong>Decision recorded: {decision}</strong>
          <p>{message}</p>
        </div>
      </div>
    </div>
  );
}

export default function PurchaseResult({ result, evaluation, decision, onDecision, headingRef, onBack, onRestart }) {
  const goal = result.goal;
  return (
    <section className="panel step-panel result" data-status={result.status} aria-labelledby="result-heading">
      <div className="result-header">
        <div className="result-purchase">
          <p className="result-item">{result.item}</p>
          <p className="result-price">{formatDollars(result.price)}</p>
        </div>
        <div className="result-summary">
          <span className="verdict-mark" aria-hidden="true">{RESULT_MARKS[result.status]}</span>
          <div className="result-copy">
            <h2 id="result-heading" ref={headingRef} tabIndex={-1} className="verdict">{LABELS[result.status]}</h2>
            <p>{result.explanation}</p>
          </div>
        </div>
      </div>

      <div className="result-details">
        <div className="result-breakdown">
          <h3>Budget impact</h3>
          <dl className="metrics">
            <Amount label="Monthly discretionary income" amount={result.discretionary_income} />
            <Amount label="Checking after purchase" amount={result.checking_after_purchase} />
            <Amount label="Monthly amount left before savings" amount={result.monthly_after_purchase} />
            {result.total_debt !== null && <Amount label="Reported total debt" amount={result.total_debt} />}
          </dl>
        </div>
        {goal && (
          <div className="goal-impact">
            <h3 className="goal-heading">Savings goal <span>{goal.name}</span></h3>
            <dl className="metrics">
              <Amount label="Remaining target" amount={goal.remaining_target} />
              <Amount label="This month’s contribution due" amount={goal.contribution_due} />
              <Amount label="Contribution before purchase" amount={goal.contribution_before_purchase} />
              <Amount label="Contribution after purchase" amount={goal.contribution_after_purchase} />
            </dl>
            {goal.existing_contribution_shortfall !== '0.00' && (
              <p>Before this purchase, your monthly budget was already {formatDollars(goal.existing_contribution_shortfall)} short of the contribution due.</p>
            )}
            {goal.purchase_contribution_reduction !== '0.00' && (
              <p>This purchase would reduce the supported contribution by {formatDollars(goal.purchase_contribution_reduction)}.</p>
            )}
          </div>
        )}
      </div>
      <p className="assumptions">
        This estimate assumes steady income, complete expenses, no unexpected spending, and a one-time payment from checking this month.
      </p>

      <TradeoffExplanation evaluation={evaluation}>
        <WhatIfGame result={result} evaluation={evaluation} />
      </TradeoffExplanation>

      <PurchaseDecision
        decision={decision}
        onDecision={onDecision}
        fitsPlan={result.status === 'fits_plan'}
      />
      <div className="step-actions">
        <button className="secondary" type="button" onClick={onBack}>Back</button>
        <button className="primary" type="button" onClick={onRestart}>Check another purchase</button>
      </div>
    </section>
  );
}
