import { useEffect, useState } from "react";
import { api, download } from "../api";
import { DateRange, Err, Totals, money, qs } from "../ui";

export default function Reports() {
  const [range, setRange] = useState({ from: "", to: "" });
  const [rep, setRep] = useState("");
  const [reps, setReps] = useState([]);
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const params = { ...range, rep };

  useEffect(() => {
    api("/users/?role=rep").then(setReps);
  }, []);

  useEffect(() => {
    api(`/reports/sales/${qs(params)}`).then(setData).catch((x) => setErr(x.message));
  }, [range.from, range.to, rep]);

  const csv = () => download(`/reports/sales/${qs({ ...params, export: "csv" })}`, "sales-report.csv").catch((x) => setErr(x.message));
  const t = data?.totals;
  const repName = reps.find((r) => String(r.id) === String(rep));

  return (
    <section className="card">
      <h2>Sales report</h2>
      <p className="muted">Completed leads, counted on the date they were completed, with each representative&apos;s commission share.</p>

      <div className="row noprint">
        <label className="inline">
          <span>Sales representative</span>
          <select value={rep} onChange={(e) => setRep(e.target.value)}>
            <option value="">All</option>
            {reps.map((r) => (
              <option key={r.id} value={r.id}>{r.first_name} {r.last_name}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="noprint"><DateRange range={range} setRange={setRange} presets /></div>
      <div className="row noprint">
        <button onClick={csv} disabled={!data}>Download CSV</button>
        {/* <button className="ghost" onClick={() => window.print()}>Print report</button> */}
      </div>

      <Err text={err} />

      {data && (
        <>
          <p>
            <b>Period:</b> {range.from || "the beginning"} to {range.to || "today"} · {repName ? `${repName.first_name} ${repName.last_name}` : "all sales representatives"}
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Completed</th>
                  <th>Company</th>
                  <th>Contact</th>
                  <th>Sales representative</th>
                  <th>Lead source</th>
                  <th>Products</th>
                  <th>Value</th>
                  <th>Commission split</th>
                  <th>Commission</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr key={r.reference_id}>
                    <td>{r.reference_id}</td>
                    <td>{r.completed_at}</td>
                    <td>{r.company_name}</td>
                    <td>{r.contact_name}</td>
                    <td>{r.rep}</td>
                    <td>{r.strategy}</td>
                    <td>{r.products}</td>
                    <td>{money(r.value)}</td>
                    <td>{r.commission_split || "Not set"}</td>
                    <td>{money(r.commission)}</td>
                  </tr>
                ))}
                {data.rows.length === 0 && (
                  <tr>
                    <td colSpan={10} className="muted">No sales were completed in this period.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <Totals items={[["Sales", t.sales], ["Total value", money(t.value)], ["Commission", money(t.commission)]]} />

          <h3>By sales representative</h3>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Sales representative</th><th>Sales</th><th>Value</th><th>Commission</th></tr>
              </thead>
              <tbody>
                {data.by_rep.map((r) => (
                  <tr key={r.rep}>
                    <td>{r.rep}</td>
                    <td>{r.sales}</td>
                    <td>{money(r.value)}</td>
                    <td>{money(r.commission)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
