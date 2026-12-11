import { useEffect, useState } from "react";
import { api, isLoggedIn, login, setTokens } from "./api";
import Dashboard from "./pages/Dashboard";
import Leads from "./pages/Leads";
import Products from "./pages/Products";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import Users from "./pages/Users";

function Login({ onDone }) {
  const [f, setF] = useState({ username: "", password: "" });
  const [err, setErr] = useState("");
  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      await login(f.username, f.password);
      onDone();
    } catch (x) {
      setErr(x.message);
    }
  };
  return (
    <form className="login" onSubmit={submit}>
      <div>
      <strong style={{ fontSize: "22px", letterSpacing: "-0.5px" }}>
        LeadTrack
      </strong>
      <small style={{ display: "block", fontSize: "11px", opacity: 0.7 }}>
      Lead & Commission Hub
      </small>
    </div>
      <span className="muted">Welcome back!</span>
      <label><span>Username</span><input autoFocus value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} /></label>
      <label><span>Password</span><input type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></label>
      {err && <p className="error" role="alert">{err}</p>}
      <button>Sign in</button>
    </form>
  );
}

const REP_TABS = [["dashboard", "Dashboard"], ["leads", "Leads"]];
const MANAGER_TABS = [["dashboard", "Dashboard"], ["leads", "Leads"], ["reports", "Reports"], ["users", "Users"], ["products", "Products"], ["settings", "Settings"]];
const ROLE_LABEL = { admin: "Manager", rep: "Sales representative" };

export default function App() {
  const [auth, setAuth] = useState(isLoggedIn());
  const [me, setMe] = useState(null);
  const [tab, setTab] = useState("dashboard");

  useEffect(() => {
    if (auth) api("/me/").then(setMe).catch(() => { setTokens(null); setAuth(false); });
  }, [auth]);

  if (!auth) return <Login onDone={() => setAuth(true)} />;
  if (!me) return null;

  const isManager = me.role === "admin";
  const tabs = isManager ? MANAGER_TABS : REP_TABS;
  const pages = {
    dashboard: <Dashboard me={me} />,
    leads: <Leads me={me} />,
    reports: <Reports />,
    users: <Users />,
    products: <Products />,
    settings: <Settings />,
  };

  return (
    <div className="app">
      
<header className="noprint">
  <div>
    <strong style={{ fontSize: "22px", letterSpacing: "-0.5px" }}>
      LeadTrack
    </strong>
    <small style={{ display: "block", fontSize: "11px", opacity: 0.7 }}>
     Lead & Commission Hub
    </small>
  </div>

  <nav aria-label="Main">
    {tabs.map(([key, label]) => (
      <button
        key={key}
        className={tab === key ? "on" : ""}
        aria-current={tab === key ? "page" : undefined}
        onClick={() => setTab(key)}
      >
        {label}
      </button>
    ))}
  </nav>

  <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
    <div
      style={{
        width: "36px",
        height: "36px",
        borderRadius: "50%",
        background: "#e8efff",
        color: "#1d4ed8",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontWeight: "700",
        fontSize: "13px",
      }}
    >
      {(me.name || "U")
        .split(" ")
        .filter(Boolean)
        .slice(0, 2)
        .map((n) => n[0])
        .join("")
        .toUpperCase()}
    </div>

    <span>
      <strong>{me.name}</strong>
      <small style={{ display: "block", fontSize: "11px", opacity: 0.7 }}>
        {ROLE_LABEL[me.role]}
      </small>
    </span>

    <button
  className="link"
  title="Sign out of LeadTrack"
  onClick={() => {
    setTokens(null);
    setAuth(false);
    setMe(null);
    setTab("dashboard");
  }}
>
  ↪ Sign out
</button>
  </div>
</header>

      <main>{pages[tab] ?? pages.dashboard}</main>
    </div>
  );
}
