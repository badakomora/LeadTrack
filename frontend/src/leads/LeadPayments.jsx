import { useState } from "react";
import { dateLabel, money } from "../ui";
import MpesaPaymentDialog from "./MpesaPaymentDialog";
import MpesaRequests from "./MpesaRequests";

export default function LeadPayments({ lead, onRecorded }) {
  const [paying, setPaying] = useState(false);
  const canPay = lead.can_update && Number(lead.balance) > 0;

  return (
    <section className="panel grid" aria-labelledby="payments-title">
      <div className="row between">
        <h3 id="payments-title">Payments</h3>
        {canPay && <button onClick={() => setPaying(true)}>Pay with M-Pesa</button>}
      </div>
      <div className="stats">
        <div><b>{money(lead.total_value)}</b><span>Total sold</span></div>
        <div><b>{money(lead.amount_paid)}</b><span>Paid to date</span></div>
        <div><b>{money(lead.balance)}</b><span>Balance owed</span></div>
      </div>

      {lead.payments.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Date paid</th><th>Method</th><th>Reference</th><th>Amount</th><th>Recorded by</th></tr>
            </thead>
            <tbody>
              {lead.payments.map((payment) => (
                <tr key={payment.id}>
                  <td>{dateLabel(payment.paid_on)}</td>
                  <td>{payment.method_label}</td>
                  <td>{payment.reference || "None given"}</td>
                  <td>{money(payment.amount)}</td>
                  <td>{payment.recorded_by_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {lead.mpesa_requests.length > 0 && (
        <>
          <h3>M-Pesa prompts</h3>
          <MpesaRequests lead={lead} onSettled={onRecorded} />
        </>
      )}

      {paying && <MpesaPaymentDialog lead={lead} onClose={() => setPaying(false)} onRecorded={onRecorded} />}
    </section>
  );
}
