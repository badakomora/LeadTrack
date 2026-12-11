import { useEffect, useState } from "react";
import { blankPayment, money } from "../ui";
import PaymentFields from "./PaymentFields";

const PAYMENT_STATUSES = ["completed", "partially_won"];

export default function LeadUpdate({ lead, isManager, pendingChangeCount, saving, onSubmit }) {
  const [status, setStatus] = useState(lead.status);
  const [comment, setComment] = useState("");
  const [payment, setPayment] = useState(blankPayment);

  useEffect(() => {
    setStatus(lead.status);
  }, [lead.id, lead.status]);

  if (!lead.can_update) {
    return (
      <p className="muted">
        {isManager ? "Managers view leads; sales representatives update them." : "This lead is closed."}
      </p>
    );
  }

  const changed = status !== lead.status;
  const takesPayment = changed && PAYMENT_STATUSES.includes(status);
  // Money already received (for example through M-Pesa) counts; a new payment is asked for only when it is still missing.
  const paymentNeeded = takesPayment && (status === "completed" ? Number(lead.balance) > 0 : Number(lead.amount_paid) <= 0);
  const showPayment = paymentNeeded || lead.status === "partially_won";
  const readyToSave = Boolean(comment.trim()) && (!paymentNeeded || Boolean(payment.amount));

  const changePayment = (key, value) => setPayment((p) => ({ ...p, [key]: value }));

  const submit = async () => {
    const saved = await onSubmit({
      status,
      comment: comment.trim(),
      payment: showPayment && payment.amount ? payment : null,
    });
    if (saved) {
      setComment("");
      setPayment(blankPayment());
    }
  };

  return (
    <section className="panel grid" aria-labelledby="update-title">
      <h3 id="update-title">Update this lead</h3>
      <p className="muted">
        {pendingChangeCount > 0
          ? `${pendingChangeCount} product ${pendingChangeCount === 1 ? "change" : "changes"} above will be saved with this update, as one history entry.`
          : "Product changes, a status change and money received are saved together with your comment, as one history entry."}
      </p>
      <label className="inline">
        <span>Status</span>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          {lead.status_options.map(({ value, label }) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </label>
      {showPayment && (
        <>
          <p className="muted">
            {paymentNeeded
              ? "Won and Partially Won need the money received."
              : "Record money received on this lead, if any. Leave the amount empty for none."}{" "}
            Total sold {money(lead.total_value)}, balance owed {money(lead.balance)}.
          </p>
          <PaymentFields values={payment} onChange={changePayment} />
        </>
      )}
      <label>
        <span>Comment *</span>
        <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} />
      </label>
      <div className="row">
        <button type="button" disabled={!readyToSave || saving} onClick={submit}>
          {saving ? "Saving..." : "Comment changes and update lead"}
        </button>
      </div>
    </section>
  );
}
