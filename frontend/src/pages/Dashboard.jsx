import { useEffect, useState } from "react";
import { api } from "../api";
import { DateRange, money, qs } from "../ui";
import ClosingSoon from "./ClosingSoon";

const COMPANY_MONTHLY_TARGET = 500000;
const REP_MONTHLY_TARGET = 70000;

function SalesTarget({ title, target, achieved }) {
  const percentage = target > 0
    ? Math.round((achieved / target) * 100)
    : 0;

  const progress = Math.min(100, Math.max(0, percentage));
  const remaining = Math.max(0, target - achieved);
  const completed = achieved >= target;

  return (
    <section className="card">
      <h3>{title}</h3>

      <div className="stats">
        <div>
          <b>{money(target)}</b>
          <span>Monthly target</span>
        </div>

        <div>
          <b>{money(achieved)}</b>
          <span>Won sales</span>
        </div>

        <div>
          <b>{percentage}%</b>
          <span>Target achieved</span>
        </div>

        <div>
          <b>{money(remaining)}</b>
          <span>Remaining target</span>
        </div>
      </div>

      <div
        style={{
          width: "100%",
          height: "10px",
          background: "#e5e7eb",
          borderRadius: "10px",
          overflow: "hidden",
          marginTop: "12px",
        }}
      >
        <div
          style={{
            width: `${progress}%`,
            height: "100%",
            background: completed ? "#16a34a" : "#2563eb",
            borderRadius: "10px",
            transition: "width 0.4s ease",
          }}
        />
      </div>

      <p className="muted">
        {completed
          ? "Congratulations! Monthly sales target achieved."
          : `${money(remaining)} remaining to reach the monthly target.`}
      </p>
    </section>
  );
}

export default function Dashboard({ me }) {
  const isManager = me.role === "admin";

  const [range, setRange] = useState({
    from: "",
    to: "",
  });

  const [s, setS] = useState(null);

  useEffect(() => {
    api(`/summary/${qs(range)}`)
      .then(setS)
      .catch(() => setS(null));
  }, [range.from, range.to]);

  return (
    <>
      <section className="card">
        <h2>Dashboard</h2>
        <DateRange range={range} setRange={setRange} />
      </section>

      {s && (
        <>
          {/* Monthly Sales Target */}
          {isManager ? (
            <SalesTarget
              title="Company Monthly Sales Target"
              target={COMPANY_MONTHLY_TARGET}
              achieved={Number(s.completed_value || 0)}
            />
          ) : (
            s.pipeline && (
              <SalesTarget
                title="My Monthly Sales Target"
                target={REP_MONTHLY_TARGET}
                achieved={Number(s.pipeline.won.value || 0)}
              />
            )
          )}

          {/* Dashboard Statistics */}
          {isManager ? (
            <div className="stats">
              <div>
                <b>{s.total_leads}</b>
                <span>Leads in period</span>
              </div>

              <div>
                <b>{s.active_leads}</b>
                <span>Active leads now</span>
              </div>

              {s.leads_by_status.map((x) => (
                <div key={x.key}>
                  <b>{x.count}</b>
                  <span>{x.label}</span>
                </div>
              ))}

              <div>
                <b>{money(s.commission_total)}</b>
                <span>Commission on won leads</span>
              </div>
            </div>
          ) : (
            s.pipeline && (
              <div className="stats">
                <div>
                  <b>{s.pipeline.active.count}</b>
                  <span>Active leads</span>
                </div>

                <div>
                  <b>{s.pipeline.active.worked_count}</b>
                  <span>Active leads you worked on</span>
                </div>

                <div>
                  <b>{money(s.pipeline.active.value)}</b>
                  <span>Active value on your leads</span>
                </div>

                <div>
                  <b>{money(s.pipeline.partially_won.balance)}</b>
                  <span>Balance still owed on your leads</span>
                </div>

                <div>
                  <b>{s.pipeline.won.count}</b>
                  <span>Your won in period</span>
                </div>

                <div>
                  <b>{s.pipeline.lost.count}</b>
                  <span>Your lost in period</span>
                </div>
              </div>
            )
          )}

          {/* Closing Soon */}
          <ClosingSoon
            leads={s.closing_soon}
            closingBefore={s.closing_before}
          />

          {/* Commission by Representative - Manager Only */}
          {isManager && (
            <section className="card">
              <h3>Commission by sales representative</h3>

              {s.commission_by_rep.length === 0 ? (
                <p className="muted">
                  No leads have been won in this period.
                </p>
              ) : (
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Sales representative</th>
                        <th>Won sales</th>
                        <th>Value</th>
                        <th>Commission</th>
                      </tr>
                    </thead>

                    <tbody>
                      {s.commission_by_rep.map((r) => (
                        <tr key={r.rep}>
                          <td>{r.name}</td>
                          <td>{r.sales}</td>
                          <td>{money(r.value)}</td>
                          <td>{money(r.commission)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </>
      )}
    </>
  );
}