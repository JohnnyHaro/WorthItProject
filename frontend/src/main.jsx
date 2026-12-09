import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import Account from './Account.jsx';
import PurchaseResult from './PurchaseResult.jsx';
import { demoProfiles } from './demoProfiles.js';
import {
  BUDGET_STEP,
  CHECKING_STEP,
  RESULT_STEP,
  emptyForm,
  findFieldError,
  findStepForField,
  makePurchaseRequest,
  savingsFields,
  steps,
} from './purchaseForm.js';
import './styles.css';

function Field({ id, label, value, onChange, error, format }) {
  const isMoney = format !== 'name';
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className={isMoney ? 'money-input' : undefined}>
        {isMoney && <span aria-hidden="true">$</span>}
        <input
          id={id}
          type="text"
          inputMode={isMoney ? 'decimal' : undefined}
          placeholder={isMoney ? '0.00' : undefined}
          value={value}
          required={format !== 'optional'}
          onChange={(event) => onChange(event.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? id + '-error' : undefined}
        />
      </div>
      {error && <p id={id + '-error'} className="field-error">{error}</p>}
    </div>
  );
}

function App() {
  const [form, setForm] = useState(emptyForm);
  const [step, setStep] = useState(0);
  const [demoIndex, setDemoIndex] = useState(-1);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [decision, setDecision] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const activeRequest = useRef(null);
  const nextDemoIndex = useRef(0);
  const stepHeading = useRef(null);
  const previousStep = useRef(step);
  const currentStep = steps[step];
  const isCheckingStep = step === CHECKING_STEP;
  const submitLabel = isCheckingStep ? 'Analyze purchase' : 'Continue';

  useEffect(() => {
    // Move keyboard focus to the new heading when the user changes steps.
    if (previousStep.current !== step) stepHeading.current?.focus();
    previousStep.current = step;
  }, [step]);

  useEffect(() => {
    if (error?.field) document.getElementById(error.field)?.focus();
  }, [error]);

  function clearAnalysis() {
    // An old response must not appear after the user edits the form or goes back.
    activeRequest.current?.abort();
    activeRequest.current = null;
    setResult(null);
    setError(null);
    setDecision(null);
    setIsAnalyzing(false);
  }

  function loadDemo() {
    const index = nextDemoIndex.current;
    clearAnalysis();
    setForm(demoProfiles[index]);
    setDemoIndex(index);
    // Return to the first demo after the last one.
    nextDemoIndex.current = (index + 1) % demoProfiles.length;
    setStep(0);
  }

  function goBack() {
    clearAnalysis();
    setStep(step - 1);
  }

  function restartPurchase() {
    clearAnalysis();
    setForm((currentForm) => ({ ...currentForm, purchase: emptyForm.purchase }));
    setDemoIndex(-1);
    setStep(0);
  }

  function profileToSave() {
    const fields = [
      ...steps[BUDGET_STEP].fields,
      ...steps[CHECKING_STEP].fields,
    ];
    if (form.goalEnabled) fields.push(...savingsFields);
    const fieldError = findFieldError(fields, form);
    if (fieldError) throw new Error(fieldError.label + '. ' + fieldError.message);
    return { profile: form.profile, goal: form.goalEnabled ? form.goal : null };
  }

  function applySavedProfile({ profile, goal }) {
    clearAnalysis();
    setForm((currentForm) => ({
      ...currentForm,
      profile,
      goalEnabled: goal !== null,
      goal: goal ?? emptyForm.goal,
    }));
    setDemoIndex(-1);
    setStep((stepNumber) => stepNumber === RESULT_STEP ? CHECKING_STEP : stepNumber);
  }

  function clearSignedOutDraft() {
    clearAnalysis();
    setForm(emptyForm);
    setDemoIndex(-1);
    setStep(0);
  }

  function updateField(group, name, value) {
    clearAnalysis();
    // Copy the form and the group being edited so React sees a new value.
    setForm((currentForm) => ({
      ...currentForm,
      [group]: { ...currentForm[group], [name]: value },
    }));
  }

  function renderField({ id, label, format }) {
    const [group, name] = id.split('.');
    return (
      <Field
        key={id}
        id={id}
        label={label}
        format={format}
        value={form[group][name]}
        onChange={(value) => updateField(group, name, value)}
        error={error?.field === id ? error.message : undefined}
      />
    );
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (isAnalyzing) return;

    const fields = [...currentStep.fields];
    if (isCheckingStep && form.goalEnabled) fields.push(...savingsFields);
    const fieldError = findFieldError(fields, form);
    if (fieldError) {
      setError(fieldError);
      return;
    }
    clearAnalysis();
    if (isCheckingStep) {
      analyzePurchase();
      return;
    }
    setStep(step + 1);
  }

  async function analyzePurchase() {
    const controller = new AbortController();
    activeRequest.current = controller;
    setIsAnalyzing(true);
    try {
      const response = await fetch('/api/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify(makePurchaseRequest(form)),
      });
      if (response.status === 422) {
        const fieldError = await response.json();
        if (controller.signal.aborted) return;
        const stepWithError = findStepForField(fieldError.field, form.goalEnabled);
        if (stepWithError >= 0) {
          setStep(stepWithError);
          setError(fieldError);
        } else {
          setError({ message: fieldError.message });
        }
        return;
      }
      if (!response.ok) throw new Error('Evaluation unavailable');

      const purchaseResult = await response.json();
      if (controller.signal.aborted) return;
      setResult(purchaseResult);
      setStep(RESULT_STEP);
    } catch {
      if (!controller.signal.aborted) {
        setError({ message: 'WorthIt couldn’t complete this analysis. Check that the backend is running and try again.' });
      }
    } finally {
      // An old request may finish after a new one starts. Leave the new one alone.
      if (activeRequest.current === controller) {
        activeRequest.current = null;
        setIsAnalyzing(false);
      }
    }
  }

  return (
    <>
      <header className="site-header">
        <div className="shell header-inner">
          <span className="brand"><span aria-hidden="true" className="brand-icon">W</span>WorthIt</span>
          <div className="header-actions">
            <span className="mode">Local prototype</span>
            <Account getProfile={profileToSave} onLoadProfile={applySavedProfile} onSignOut={clearSignedOutDraft} />
          </div>
        </div>
      </header>
      <main className="shell workspace">
        <div className="intro">
          <div>
            <h1>Check a purchase</h1>
            <p>See how it fits your monthly budget and savings goal.</p>
          </div>
          <div className="demo-controls">
            <button className="secondary demo-button" type="button" onClick={loadDemo}>
              Load demo data
            </button>
            <p className="demo-status" role="status">
              {demoIndex >= 0 && `Loaded demo ${demoIndex + 1} of ${demoProfiles.length}`}
            </p>
          </div>
        </div>

        <ol className="steps" role="list" aria-label="Purchase check progress">
          {steps.map(({ label }, index) => (
            <li key={label} className={index < step ? 'complete' : undefined} aria-current={index === step ? 'step' : undefined}>
              <span className="step-number" aria-hidden="true">{index < step ? '✓' : index + 1}</span>
              <span>{label}</span>
            </li>
          ))}
        </ol>

        {step === RESULT_STEP ? (
          <PurchaseResult
            result={result}
            evaluation={makePurchaseRequest(form)}
            decision={decision}
            onDecision={setDecision}
            headingRef={stepHeading}
            onBack={goBack}
            onRestart={restartPurchase}
          />
        ) : (
          <form key={step} className="panel step-panel" data-step={step} aria-labelledby="step-heading" onSubmit={handleSubmit} noValidate>
            <h2 id="step-heading" ref={stepHeading} tabIndex={-1}>{currentStep.heading}</h2>
            <p className="hint">{currentStep.hint}</p>
            <div className="field-grid">{currentStep.fields.map(renderField)}</div>
            {isCheckingStep && (
              <div className="goal-form">
                <label className="check">
                  <input
                    type="checkbox"
                    checked={form.goalEnabled}
                    onChange={(event) => {
                      clearAnalysis();
                      const checked = event.target.checked;
                      setForm((values) => ({ ...values, goalEnabled: checked }));
                    }}
                  />
                  Include a savings goal (optional)
                </label>
                {form.goalEnabled && (
                  <div className="goal-fields">
                    <p className="hint">WorthIt counts the savings you enter here toward this goal.</p>
                    <div className="field-grid">{savingsFields.map(renderField)}</div>
                  </div>
                )}
              </div>
            )}
            {error && !error.field && <p className="error-summary" role="alert">{error.message}</p>}
            <div className="step-actions">
              {step > 0 && <button className="secondary" type="button" onClick={goBack}>Back</button>}
              <button className="primary" type="submit" disabled={isAnalyzing}>
                {isAnalyzing ? 'Analyzing…' : submitLabel}
              </button>
            </div>
          </form>
        )}

        <p className="notice">WorthIt provides informational analysis based on your inputs. It does not provide professional financial advice.</p>
      </main>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
