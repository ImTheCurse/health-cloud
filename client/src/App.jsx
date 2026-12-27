import { useCallback, useEffect, useMemo, useState } from "react";

import ProfileDialog from "./ProfileDialog.jsx";
import SideMenu from "./SideMenu.jsx";
import SignalField from "./SignalField.jsx";
import UserMenu from "./UserMenu.jsx";
import { API_BASE, connectUrl, fetchAccount, fetchProfile, signOut } from "./api.js";
import Dashboard from "./dashboard/Dashboard.jsx";
import { ProfileContext } from "./dashboard/profileContext.js";
import { useUrlState } from "./dashboard/useUrlState.js";

const LOADING = "loading";
const DISCONNECTED = "disconnected";
const RECORDING = "recording";
const UNREACHABLE = "unreachable";

export default function App() {
  const [state, setState] = useState(LOADING);
  const [account, setAccount] = useState(null);
  const [profile, setProfile] = useState(undefined);
  const [asking, setAsking] = useState(false);
  const [view, updateView] = useUrlState();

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

  const openPage = (group, section) =>
    updateView({ group, section, chart: null, focus: null }, { push: true });

  return (
    <main className={recording ? "page wide" : "page"}>
      <header className="masthead">
        <div className="masthead-start">
          {recording && <SideMenu state={view} onOpen={openPage} />}
          <span className="wordmark">health·cloud</span>
        </div>
        {recording ? (
          <UserMenu
            account={account}
            profile={profile}
            onConnect={connect}
            onProfile={profileContext.ask}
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
          <Dashboard state={view} update={updateView} />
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

function describeState(state, account) {
  if (state === LOADING) return "checking";
  if (state === UNREACHABLE) return "offline";
  if (state === DISCONNECTED) return "not connected";
  return account?.needs_reconsent ? "needs reconnecting" : "connected";
}
