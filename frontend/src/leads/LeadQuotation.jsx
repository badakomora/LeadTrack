import { useState } from "react";
import { fdatetime } from "../ui";
import QuotationSheet from "./QuotationSheet";

export default function LeadQuotation({ lead, onMarkSent }) {
  const [showing, setShowing] = useState(false);
  const [sending, setSending] = useState(false);
  const inReview = Boolean(lead.quotation_sent_at);

  const print = () => {
    setShowing(true);
    setTimeout(() => window.print(), 50);
  };

  const markSent = async () => {
    setSending(true);
    await onMarkSent();
    setSending(false);
  };

  return (
    <section className="panel grid" aria-labelledby="quotation-title">
      <div className="row between">
        <h3 id="quotation-title">Quotation</h3>
        {inReview ? <span className="pill product_introduced">In review</span> : <span className="pill">Not yet sent</span>}
      </div>
      <p className="muted">
        {inReview
          ? `Sent to ${lead.contact_name} on ${fdatetime(lead.quotation_sent_at)} and waiting for the customer's response. Changing the products returns it to Not yet sent, so the revised quotation can be sent.`
          : `Preview or print the quotation, then send it to ${lead.contact_name} from your own mail. Mark it as sent once it has gone out; it then shows as In review.`}
      </p>
      <div className="row">
        <button type="button" className="ghost" aria-expanded={showing} onClick={() => setShowing(!showing)}>
          {showing ? "Hide quotation" : "Preview quotation"}
        </button>
        <button type="button" className="ghost" onClick={print}>Print or save as PDF</button>
        {!inReview && (
          <button type="button" disabled={sending} onClick={markSent}>{sending ? "Saving..." : "Mark as sent"}</button>
        )}
      </div>
      {showing && <QuotationSheet lead={lead} />}
    </section>
  );
}
