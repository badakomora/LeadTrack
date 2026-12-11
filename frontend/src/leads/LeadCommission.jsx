import { useEffect, useState } from "react";
import { money } from "../ui";

const fullName = (user) => `${user.first_name} ${user.last_name}`.trim() || user.username;

const initialPercents = (lead) => Object.fromEntries(lead.commission_splits.map((s) => [s.rep, String(Number(s.percent))]));

export default function LeadCommission({ lead, reps, message, onSave }) {
  const [percents, setPercents] = useState(() => initialPercents(lead));
  const splitsKey = JSON.stringify(lead.commission_splits);

  useEffect(() => {
    setPercents(initialPercents(lead));
  }, [lead.id, splitsKey]);

  const people = [
    ...reps.map((rep) => ({ id: rep.id, name: fullName(rep) })),
    ...lead.commission_splits
      .filter((s) => !reps.some((rep) => rep.id === s.rep))
      .map((s) => ({ id: s.rep, name: s.rep_name })),
  ];
  const workByRep = Object.fromEntries(lead.work_summary.map((w) => [w.rep, w.activities]));
  const percentOf = (id) => Number(percents[id]) || 0;
  const commissionOf = (id) => (Number(lead.total_value) * percentOf(id)) / 100;
  const totalPercent = people.reduce((sum, p) => sum + percentOf(p.id), 0);
  const totalCommission = people.reduce((sum, p) => sum + commissionOf(p.id), 0);
  const overLimit = totalPercent > 100;

  const submit = (e) => {
    e.preventDefault();
    onSave(people.map((p) => ({ rep: p.id, percent: percentOf(p.id) })));
  };

  return (
    <section className="panel grid" aria-labelledby="commission-title">
      <h3 id="commission-title">Commission split</h3>
      <p className="muted">
        Set each sales representative&apos;s share of this lead&apos;s commission, by hand. Shares can add up to 100%; any part left unassigned stays with the company. The lead value is {money(lead.total_value)}. Saving on a Won lead marks it Commission Assigned.
      </p>
      <form className="grid" onSubmit={submit}>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Sales representative</th>
                <th>What they did on this lead</th>
                <th>Share (%)</th>
                <th>Commission</th>
              </tr>
            </thead>
            <tbody>
              {people.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td>{workByRep[p.id]?.join(", ") || "Not worked on this lead"}</td>
                  <td>
                    <input
                      type="number"
                      min="0"
                      max="100"
                      step="0.01"
                      className="narrow"
                      aria-label={`Share for ${p.name} (%)`}
                      value={percents[p.id] ?? ""}
                      onChange={(e) => setPercents({ ...percents, [p.id]: e.target.value })}
                    />
                  </td>
                  <td>{money(commissionOf(p.id))}</td>
                </tr>
              ))}
              {people.length === 0 && (
                <tr>
                  <td colSpan={4} className="muted">No active sales representatives yet.</td>
                </tr>
              )}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">Total</th>
                <td />
                <td>{totalPercent}%</td>
                <td>{money(totalCommission)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
        {overLimit && <p role="alert">The shares add up to {totalPercent}%. Together they cannot be more than 100%.</p>}
        {message && <p className="ok" role="status">{message}</p>}
        <div className="row">
          <button disabled={overLimit || people.length === 0}>Save commission split</button>
        </div>
      </form>
    </section>
  );
}
