import { useEffect, useState } from "react";
import { api } from "../api";
import LeadDetail from "../leads/LeadDetail";
import NewLeadForm from "../leads/NewLeadForm";
import { DateRange, Pager, Pill, STATUS, Totals, fdate, money, qs, usePaged } from "../ui";

export default function Leads({ me }) {
  const isManager = me.role === "admin";
  const [f, setF] = useState({ status: "", scope: "", rep: "", q: "" });
  const [range, setRange] = useState({ from: "", to: "" });
  const [reps, setReps] = useState([]);
  const [openId, setOpenId] = useState(null);
  const [adding, setAdding] = useState(false);
  const [totals, setTotals] = useState(null);
  const [version, setVersion] = useState(0);

  const params = { ...f, ...range };
  const list = usePaged("/leads/", params);

  useEffect(() => {
    if (isManager) api("/users/?role=rep").then(setReps);
  }, [isManager]);

  useEffect(() => {
    api(`/leads/totals/${qs(params)}`).then(setTotals).catch(() => setTotals(null));
  }, [JSON.stringify(params), version]);

  const refresh = () => {
    list.reload();
    setVersion((v) => v + 1);
  };

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const columnCount = isManager ? 10 : 8;

  return (
    <>
      {!isManager && !adding && (
        <div>
          <button onClick={() => setAdding(true)}>New lead</button>
        </div>
      )}

      {adding && (
        <NewLeadForm
          onCreated={() => {
            setAdding(false);
            refresh();
          }}
          onCancel={() => setAdding(false)}
        />
      )}

      {openId && <LeadDetail id={openId} me={me} onChange={refresh} onClose={() => setOpenId(null)} />}

      <section className="card">
        <h2>{isManager ? "All leads" : "Leads"}</h2>
        {!isManager && (
          <p className="muted">
            You see every active lead from all Office representatives, plus closed leads you have worked on. Open an existing lead rather than creating a duplicate.
          </p>
        )}

        <div className="row">
          {isManager && (
            <label className="inline">
              <span>Office representative</span>
              <select value={f.rep} onChange={set("rep")}>
                <option value="">All</option>
                {reps.map((r) => (
                  <option key={r.id} value={r.id}>{r.first_name} {r.last_name}</option>
                ))}
              </select>
            </label>
          )}

          <label className="inline">
            <span>Status</span>
            <select value={f.status} onChange={set("status")}>
              <option value="">All</option>
              {Object.entries(STATUS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
          </label>

          {!isManager && (
            <label className="inline">
              <span>Show</span>
              <select value={f.scope} onChange={set("scope")}>
                <option value="">All visible leads</option>
                <option value="mine">My leads</option>
              </select>
            </label>
          )}

          <label className="inline">
            <span>Search</span>
            <input value={f.q} onChange={set("q")} placeholder="Company, contact, email or reference" />
          </label>
        </div>

        <DateRange range={range} setRange={setRange} />

        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Company</th>
                <th>Contact</th>
                <th>Office representative</th>
                <th>Lead source</th>
                <th>Status</th>
                <th>Value</th>
                {isManager && <th>Commission split</th>}
                {isManager && <th>Commission</th>}
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {list.results.map((l) => (
                <tr key={l.id}>
                  <td><button className="link" onClick={() => setOpenId(l.id)}>{l.reference_id}</button></td>
                  <td>{l.company_name}</td>
                  <td>{l.contact_name}</td>
                  <td>{l.owner_name}</td>
                  <td>{l.strategy_name}</td>
                  <td><Pill status={l.status} /></td>
                  <td>{money(l.total_value)}</td>
                  {isManager && (
                    <td>{l.commission_splits.map((s) => `${s.rep_name} ${Number(s.percent)}%`).join(", ") || "Not set"}</td>
                  )}
                  {isManager && <td>{money(l.commission_total)}</td>}
                  <td>{fdate(l.created_at)}</td>
                </tr>
              ))}
              {list.results.length === 0 && (
                <tr>
                  <td colSpan={columnCount} className="muted">No leads match these filters.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <Pager list={list} />

        {/* {totals && (
          <Totals
            items={[
              ["Leads", totals.total_leads],
              ["Active", totals.active_leads],
              ["Total value", money(totals.value)],
              ...(isManager
                ? [["Commission on completed", money(totals.commission_completed)], ["Commission on open leads", money(totals.commission_open)]]
                : []),
            ]}
          />
        )} */}
      </section>
    </>
  );
}
