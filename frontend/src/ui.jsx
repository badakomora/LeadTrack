 import { useEffect, useState } from "react";
import { api } from "./api";

export const STATUS = { product_introduced: "Proposal Shared", completed: "Won", partially_won: "Partially Won", cancelled: "Lost", commissioned: "Commission Assigned" };
export const PAYMENT_METHODS = [["mpesa", "M-Pesa"], ["cash", "Cash"], ["bank", "Bank transfer"], ["cheque", "Cheque"], ["card", "Card"], ["other", "Other"]];
export const blankPayment = () => ({ amount: "", paid_on: new Date().toLocaleDateString("en-CA"), method: "mpesa", reference: "" });
export const dateLabel = (value) => new Date(`${value}T00:00:00`).toLocaleDateString();
export const money = (v) => Number(v || 0).toLocaleString("en-KE", { style: "currency", currency: "KES" });
export const fdate = (v) => (v ? new Date(v).toLocaleDateString() : "");
export const fdatetime = (v) => (v ? new Date(v).toLocaleString() : "");
export const qs = (o) => { const p = new URLSearchParams(Object.entries(o).filter(([, v]) => v !== "" && v != null)); const s = p.toString(); return s ? `?${s}` : ""; };

// A list that is fetched from the API page by page and refetched when its filters change.
export function usePaged(path, params, size = 25) {
  const [data, setData] = useState({ results: [], count: 0 });
  const [page, setPage] = useState(1);
  const [tick, setTick] = useState(0);
  const key = JSON.stringify(params);
  useEffect(() => { setPage(1); }, [key]);
  useEffect(() => {
    let live = true;
    api(`${path}${qs({ ...params, page, page_size: size })}`).then((d) => live && setData(d)).catch(() => live && setData({ results: [], count: 0 }));
    return () => { live = false; };
  }, [path, key, page, tick]);
  return { ...data, page, setPage, pages: Math.max(1, Math.ceil(data.count / size)), reload: () => setTick((t) => t + 1) };
}

export function Pager({ list }) {
  return (
    <div className="pager">
      <span>{list.count} record{list.count === 1 ? "" : "s"}</span>
      <button className="ghost" disabled={list.page <= 1} onClick={() => list.setPage(list.page - 1)}>Previous</button>
      <span>Page {list.page} of {list.pages}</span>
      <button className="ghost" disabled={list.page >= list.pages} onClick={() => list.setPage(list.page + 1)}>Next</button>
    </div>
  );
}

const iso = (d) => d.toISOString().slice(0, 10);
export function DateRange({ range, setRange, presets = false }) {
  const now = new Date();
  const set = (from, to) => setRange({ from: iso(from), to: iso(to) });
  return (
    <div className="row">
      <label>From <input type="date" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} /></label>
      <label>To <input type="date" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} /></label>
      {presets && <>
        <button className="ghost" onClick={() => set(new Date(now.getFullYear(), now.getMonth(), 1), now)}>This month</button>
        <button className="ghost" onClick={() => set(new Date(now.getFullYear(), now.getMonth() - 1, 1), new Date(now.getFullYear(), now.getMonth(), 0))}>Last month</button>
        <button className="ghost" onClick={() => set(new Date(now.getFullYear(), 0, 1), now)}>This year</button>
      </>}
      {(range.from || range.to) && <button className="link" onClick={() => setRange({ from: "", to: "" })}>Clear dates</button>}
    </div>
  );
}

// The totals bar shown below a table.
export function Totals({ items }) {
  return <div className="totals">{items.map(([label, value]) => <div key={label}><span>{label}</span><b>{value}</b></div>)}</div>;
}

export const Err = ({ text }) => (text ? <p className="error" role="alert">{text}</p> : null);
export const Pill = ({ status }) => <span className={`pill ${status}`}>{STATUS[status] || status}</span>;
