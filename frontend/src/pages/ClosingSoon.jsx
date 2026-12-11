export default function ClosingSoon({ leads, closingBefore }) {
  const count = leads?.length || 0;

  return (
    <section className="card closing">
      <div>
        <h3>Closing soon</h3>
        <p className="muted">
          Expected to close by {closingBefore || "the specified date"}.
        </p>
      </div>
      <div className="closing-count">
        <b>{count}</b>
        <span>{count === 1 ? "lead" : "leads"}</span>
      </div>
    </section>
  );
}