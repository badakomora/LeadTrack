import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Err, money } from "../ui";
import { MpesaStatus, displayPhone } from "./MpesaRequests";
import { useMpesaActions, useMpesaRequest } from "./useMpesaRequest";

// Mounted when the representative opens it, so every opening starts from the lead's current phone and balance.
export default function MpesaPaymentDialog({ lead, onClose, onRecorded }) {
  const dialogRef = useRef(null);
  const maxAmount = Math.floor(Number(lead.balance));
  const [phone, setPhone] = useState(lead.contact_phone || "");
  const [amount, setAmount] = useState(String(maxAmount));
  const [request, setRequest] = useState(null);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const current = useMpesaRequest(lead.id, request, onRecorded);
  const actions = useMpesaActions(lead.id, onRecorded);

  useEffect(() => {
    const dialog = dialogRef.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  const send = async (event) => {
    event.preventDefault();
    setError("");
    setSending(true);
    try {
      setRequest(await api(`/leads/${lead.id}/mpesa/`, { method: "POST", body: { phone, amount } }));
    } catch (x) {
      setError(x.message);
    } finally {
      setSending(false);
    }
  };

  // Same phone and amount again, in one click. The server checks that the first prompt is really over.
  const sendAgain = async () => {
    const created = await actions.resend(current);
    if (created) setRequest(created);
  };

  // Back to the form, filled with what was sent, to correct the number or the amount.
  const editDetails = () => {
    setPhone(current.phone);
    setAmount(String(Math.floor(Number(current.amount))));
    setRequest(null);
    setError("");
    actions.clearError();
  };

  const waiting = current?.status === "pending";
  const settled = current && !waiting;

  return (
    <dialog ref={dialogRef} className="mpesa-dialog" aria-labelledby="mpesa-title" onClose={onClose}>
      <div className="grid">
        <h3 id="mpesa-title">Pay with M-Pesa</h3>
        <p className="muted">{lead.reference_id} · {lead.company_name}. Balance owed {money(lead.balance)}.</p>

        {!current && (
          <form className="grid" onSubmit={send}>
            <label>
              <span>M-Pesa phone number</span>
              <input type="tel" inputMode="tel" autoComplete="tel" required value={phone} onChange={(e) => setPhone(e.target.value)} />
              <small>Filled in from the contact&apos;s phone. Change it if the payment comes from another number.</small>
            </label>
            <label>
              <span>Amount (KES)</span>
              <input type="number" inputMode="numeric" min="1" step="1" max={maxAmount} required value={amount} onChange={(e) => setAmount(e.target.value)} />
              <small>Whole shillings, up to the balance owed.</small>
            </label>
            <Err text={error} />
            <div className="row">
              <button disabled={sending}>{sending ? "Sending..." : "Send M-Pesa prompt"}</button>
              <button type="button" className="ghost" onClick={onClose}>Cancel</button>
            </div>
          </form>
        )}

        {waiting && (
          <div className="grid">
            <p>Check <b>{displayPhone(current.phone)}</b> for the M-Pesa prompt and enter the PIN to pay <b>{money(current.amount)}</b>.</p>
            <div className="row">
              <MpesaStatus request={current} />
              <small>Waiting for the customer. This window updates by itself.</small>
            </div>
            <Err text={actions.error} />
            <div className="row">
              <button className="ghost" disabled={actions.busy} onClick={() => actions.refresh(current)}>Refresh</button>
              <button className="ghost" disabled={actions.busy} onClick={sendAgain}>Send again</button>
              <button className="ghost" onClick={onClose}>Close window</button>
            </div>
            <small>Customer cancelled by mistake? Press Refresh to see it, then Send again. A new prompt is only sent once the first one has ended.</small>
            <small>The prompt stays active. The payment is still recorded if the customer pays.</small>
          </div>
        )}

        {settled && current.status === "succeeded" && (
          <div className="grid">
            <p className="ok" role="status">Payment received: {money(current.amount)}. Receipt {current.mpesa_receipt || "to follow"}.</p>
            <small>It is recorded on this lead&apos;s payments and in its history.</small>
            <div className="row">
              <button onClick={onClose}>Done</button>
            </div>
          </div>
        )}

        {settled && current.status !== "succeeded" && (
          <div className="grid">
            <p className="error" role="alert">{current.result_desc || current.status_label}</p>
            <Err text={actions.error} />
            <div className="row">
              {(current.status === "failed" || current.status === "cancelled") && (
                <>
                  <button disabled={actions.busy} onClick={sendAgain}>{actions.busy ? "Sending..." : "Send again"}</button>
                  <button className="ghost" onClick={editDetails}>Change number or amount</button>
                </>
              )}
              <button className="ghost" onClick={onClose}>Close</button>
            </div>
            {(current.status === "failed" || current.status === "cancelled") && (
              <small>Send again uses {displayPhone(current.phone)} and {money(current.amount)}.</small>
            )}
          </div>
        )}
      </div>
    </dialog>
  );
}
