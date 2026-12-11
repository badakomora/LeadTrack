import { PAYMENT_METHODS } from "../ui";

export default function PaymentFields({ values, onChange }) {
  const today = new Date().toLocaleDateString("en-CA");

  return (
    <div className="fields">
      <label>
        <span>Amount paid (Ksh) *</span>
        <input type="number" min="0.01" step="0.01" required value={values.amount} onChange={(e) => onChange("amount", e.target.value)} />
      </label>
      <label>
        <span>Date paid *</span>
        <input type="date" required max={today} value={values.paid_on} onChange={(e) => onChange("paid_on", e.target.value)} />
      </label>
      <label>
        <span>How it was paid *</span>
        <select value={values.method} onChange={(e) => onChange("method", e.target.value)}>
          {PAYMENT_METHODS.map(([key, label]) => (
            <option key={key} value={key}>{label}</option>
          ))}
        </select>
      </label>
      <label>
        <span>Reference</span>
        <input value={values.reference} placeholder="M-Pesa code, bank reference or cheque number" onChange={(e) => onChange("reference", e.target.value)} />
      </label>
    </div>
  );
}
