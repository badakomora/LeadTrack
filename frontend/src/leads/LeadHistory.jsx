import { fdatetime } from "../ui";

const KIND_LABEL = { created: "Lead created", note: "Comment", quotation: "Quotation sent", payment: "Payment recorded", product: "Product change" };

function describeUpdate(c) {
  if (c.kind === "status_change") return `${c.from_label} to ${c.to_label}`;
  return KIND_LABEL[c.kind] || c.kind;
}

export default function LeadHistory({ lead }) {
  return (
    <section>
      <h3>History</h3>
      <p className="muted">Every change is kept with who made it, including products that were later changed or removed.</p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>When</th>
              <th>By</th>
              <th>Update</th>
              <th>Status at the time</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {lead.comments.map((c) => (
              <tr key={c.id}>
                <td>{fdatetime(c.created_at)}</td>
                <td>{c.author_name}</td>
                <td>{describeUpdate(c)}</td>
                <td>{c.to_label}</td>
                <td>{c.text}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
