import React, { useRef, useState } from 'react';

async function accountRequest(path, { method = 'GET', data, email } = {}) {
  const headers = {};
  if (data) headers['Content-Type'] = 'application/json';
  // The server checks that this tab still belongs to the currently signed-in account.
  if (email) headers['X-WorthIt-Account'] = email;

  const response = await fetch('/api/account' + path, {
    method,
    headers,
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!response.ok) {
    const details = await response.json().catch(() => ({}));
    const message = details.detail || details.message || 'The account request failed. Check that the backend is running and try again.';
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  // Save and sign-out return an empty success response.
  if (response.status === 204) return null;
  return response.json();
}

export default function Account({ getProfile, onLoadProfile, onSignOut }) {
  const dialog = useRef(null);
  const [account, setAccount] = useState(null);
  const [creatingAccount, setCreatingAccount] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null);

  // All account buttons use the same loading and error behavior.
  async function runAccountAction(action) {
    if (busy) return;
    setBusy(true);
    setFeedback(null);
    try {
      await action();
    } catch (error) {
      if (error.status === 401 && account) {
        setAccount(null);
        onSignOut();
      }
      let message = error.message;
      if (error instanceof TypeError) {
        message = 'Couldn’t reach WorthIt. Check that the backend is running and try again.';
      }
      setFeedback({ message, error: true });
    } finally {
      setBusy(false);
    }
  }

  function openAccount() {
    dialog.current.showModal();
    runAccountAction(async () => {
      const signedInAccount = await accountRequest('');
      if (account && account.email !== signedInAccount.email) onSignOut();
      setAccount(signedInAccount.email ? signedInAccount : null);
    });
  }

  function submitCredentials(event) {
    event.preventDefault();
    runAccountAction(async () => {
      const route = creatingAccount ? '/signup' : '/signin';
      const signedInAccount = await accountRequest(route, {
        method: 'POST',
        data: { email: email.trim(), password },
      });
      setAccount(signedInAccount);
      setPassword('');
    });
  }

  function saveProfile() {
    runAccountAction(async () => {
      await accountRequest('/profile', { method: 'PUT', data: getProfile(), email: account.email });
      setAccount({ ...account, has_profile: true });
      setFeedback({ message: 'Profile saved on this computer.' });
    });
  }

  function loadProfile() {
    runAccountAction(async () => {
      const profile = await accountRequest('/profile', { email: account.email });
      onLoadProfile(profile);
      setFeedback({ message: 'Saved profile loaded into the purchase check.' });
    });
  }

  function signOut() {
    runAccountAction(async () => {
      await accountRequest('/signout', { method: 'POST', email: account.email });
      setAccount(null);
      setEmail('');
      onSignOut();
      dialog.current.close();
    });
  }

  let heading = 'Sign in';
  if (account) {
    heading = 'Your account';
  } else if (creatingAccount) {
    heading = 'Create an account';
  }
  return (
    <>
      <button className="secondary account-button" type="button" onClick={openAccount} disabled={busy}>
        Account
      </button>
      <dialog
        className="account-dialog"
        ref={dialog}
        aria-labelledby="account-heading"
        onClose={() => {
          setPassword('');
          setCreatingAccount(false);
        }}
      >
        <div className="account-header">
          <h2 id="account-heading">{heading}</h2>
          <button type="button" className="secondary" onClick={() => dialog.current.close()}>Close</button>
        </div>
        {account ? (
          <>
            <p className="account-email">{account.email}</p>
            <p className="hint">
              {account.has_profile
                ? 'Load your saved budget and optional savings goal, or replace them with your current entries.'
                : 'Save your current budget and optional savings goal to reuse them on this computer.'}
            </p>
            <div className="account-actions">
              <button type="button" className="primary" onClick={saveProfile} disabled={busy}>Save current profile</button>
              <button type="button" className="secondary" onClick={loadProfile} disabled={busy || !account.has_profile}>Load saved profile</button>
              <button type="button" className="secondary" onClick={signOut} disabled={busy}>Sign out</button>
            </div>
          </>
        ) : (
          <>
            <p className="hint">Use a local account to save a profile. For testing, use a fictional email and a unique password.</p>
            <form onSubmit={submitCredentials}>
              <div className="account-fields">
                <div className="field">
                  <label htmlFor="account-email">Email</label>
                  <input id="account-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" required />
                </div>
                <div className="field">
                  <label htmlFor="account-password">Password</label>
                  <input
                    id="account-password"
                    type="password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    autoComplete={creatingAccount ? 'new-password' : 'current-password'}
                    minLength={creatingAccount ? 15 : undefined}
                    aria-describedby={creatingAccount ? 'password-hint' : undefined}
                    required
                  />
                  {creatingAccount && <p className="account-note" id="password-hint">Use at least 15 characters.</p>}
                </div>
              </div>
              <div className="account-actions">
                <button type="submit" className="primary" disabled={busy}>{creatingAccount ? 'Create account' : 'Sign in'}</button>
                <button
                  type="button"
                  className="secondary"
                  disabled={busy}
                  onClick={() => {
                    setCreatingAccount(!creatingAccount);
                    setPassword('');
                    setFeedback(null);
                  }}
                >
                  {creatingAccount ? 'Back to sign in' : 'Create an account'}
                </button>
              </div>
            </form>
          </>
        )}
        {busy && <p className="account-note" role="status">Working…</p>}
        {feedback && (
          <p className={feedback.error ? 'error-summary' : 'account-note'} role={feedback.error ? 'alert' : 'status'}>
            {feedback.message}
          </p>
        )}
      </dialog>
    </>
  );
}
