import { useCallback, useEffect, useMemo, useState } from "react";

import BackfillButton from "./BackfillButton.jsx";
import ProfileDialog from "./ProfileDialog.jsx";
import SignalField from "./SignalField.jsx";
import { API_BASE, connectUrl, fetchAccount, fetchProfile, signOut } from "./api.js";
import Dashboard from "./dashboard/Dashboard.jsx";
import { ProfileContext } from "./dashboard/profileContext.js";

const LOADING = "loading";
const DISCONNECTED = "disconnected";
const RECORDING = "recording";
const UNREACHABLE = "unreachable";

export default function App() {
  const [state, setState] = useState(LOADING);
  const [account, setAccount] = useState(null);
  const [profile, setProfile] = useState(undefined);
  const [asking, setAsking] = useState(false);

  const load = useCallback(async () => {
    try {
      const result = await fetchAccount();
      setAccount(result);
      setState(result ? RECORDING : DISCONNECTED);
    } catch {
      setState(UNREACHABLE);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // Asks each time the app opens until the details are given. The dashboard
  // works without them, so a failed read only leaves the comparisons out.
  const userId = account?.health_user_id;
  useEffect(() => {
    if (!userId) return undefined;
    let cancelled = false;
    fetchProfile()
      .then((answer) => {
        if (cancelled || !answer) return;
        setProfile(answer.profile);
        setAsking(answer.profile === null);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [userId]);

  const profileContext = useMemo(() => ({ profile, ask: () => setAsking(true) }), [profile]);

  const connect = () => window.location.assign(connectUrl);

  const disconnect = async () => {
    await signOut();
    setAccount(null);
    setProfile(undefined);
    setAsking(false);
    setState(DISCONNECTED);
  };

  const recording = state === RECORDING && account;

  return (
    <main className={recording ? "page wide" : "page"}>
      <header className="masthead">
        <span className="wordmark">health·cloud</span>
        {recording ? (
          <AccountStrip
            account={account}
            onConnect={connect}
            onProfile={profile === undefined ? undefined : profileContext.ask}
            onSignOut={disconnect}
          />
        ) : (
          <span className="state">{describeState(state, account)}</span>
        )}
      </header>

      {!recording && <SignalField recording={false} />}

      {state === LOADING && <Panel title="Checking the recorder." />}

      {state === UNREACHABLE && (
        <Panel title="The recorder isn't answering.">
          <p>
            Nothing answered at <code>{API_BASE}</code>, or it refused this
            page&apos;s origin. Check that the API is running and that{" "}
            <code>CORS_ORIGINS</code> lists this page, then reload.
          </p>
        </Panel>
      )}

      {state === DISCONNECTED && (
        <Panel title="Nothing recorded yet.">
          <p>
            This server holds no measurements. Connect Google Health and your
            steps, sleep and heart rate begin recording here, on hardware you
            own.
          </p>
          <p className="aside">
            Google will warn you that this app is unverified. It is — it is
            yours, and it reads your data without writing anything back.
          </p>
          <button type="button" className="action" onClick={connect}>
            Connect Google Health
          </button>
        </Panel>
      )}

      {recording && (
        <ProfileContext value={profileContext}>
          <Dashboard />
          {asking && <ProfileDialog profile={profile} onChange={setProfile} onClose={() => setAsking(false)} />}
        </ProfileContext>
      )}
    </main>
  );
}

function Panel({ title, children }) {
  return (
    <section className="panel">
      <h1>{title}</h1>
      {children}
    </section>
  );
}

// The account, reduced to one line above the dashboard: who is signed in, how
// long until Google needs consent again, and the two things to do about it.
function AccountStrip({ account, onConnect, onProfile, onSignOut }) {
  const days = account.days_until_reconsent;
  const expiring = account.needs_reconsent || days < 2;

  return (
    <div className="account">
      <span className="account-who">{account.email ?? account.health_user_id}</span>
      <span className={expiring ? "expiring" : undefined}>
        {account.needs_reconsent ? (
          "Recording stopped"
        ) : (
          <>
            Connection expires in <span className="figure">{Math.max(days, 0).toFixed(1)}</span> days
          </>
        )}
      </span>
      <span className="account-scopes">
        <span className="figure">{healthScopeCount(account)}</span> read-only permissions
      </span>
      <button type="button" className="link" onClick={onConnect}>
        {account.needs_reconsent ? "Reconnect" : "Renew"}
      </button>
      {!account.needs_reconsent && <BackfillButton />}
      {onProfile && (
        <button type="button" className="link" onClick={onProfile}>
          Profile
        </button>
      )}
      <button type="button" className="link" onClick={onSignOut}>
        Sign out
      </button>
    </div>
  );
}

// Google grants openid, email and profile alongside the health scopes, so the
// raw list is longer than the data access actually granted.
function healthScopeCount(account) {
  return account.granted_scopes.filter((scope) => scope.includes("googlehealth"))
    .length;
}

function describeState(state, account) {
  if (state === LOADING) return "checking";
  if (state === UNREACHABLE) return "offline";
  if (state === DISCONNECTED) return "not connected";
  return account?.needs_reconsent ? "needs reconnecting" : "connected";
}
