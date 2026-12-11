import { money } from "../ui";

export const QUOTE_VALID_DAYS = 14;
const COMPANY_NAME = "LeadTrack";

export const quotationNumber = (lead) => `QT-${lead.reference_id}`;

export default function QuotationSheet({ lead }) {
  const issued = new Date();
  const validUntil = new Date(issued.getTime() + QUOTE_VALID_DAYS * 24 * 60 * 60 * 1000);

  return (
    <article className="quotation-sheet" aria-label={`Quotation ${quotationNumber(lead)}`}>
      <header className="quotation-head">
        <div>
          <p className="quotation-company">{COMPANY_NAME}</p>
          <h3>Quotation</h3>
        </div>
        <div className="quotation-number">
          <span>Quotation no.</span>
          <b>{quotationNumber(lead)}</b>
        </div>
      </header>

      <dl className="quotation-meta">
        <div><dt>Issued</dt><dd>{issued.toLocaleDateString()}</dd></div>
        <div><dt>Valid until</dt><dd>{validUntil.toLocaleDateString()}</dd></div>
        <div><dt>Prepared by</dt><dd>{lead.owner_name}</dd></div>
        <div><dt>Customer</dt><dd>{lead.company_name}</dd></div>
        <div><dt>Attention</dt><dd>{lead.contact_name}{lead.contact_title ? `, ${lead.contact_title}` : ""}</dd></div>
        <div><dt>Email</dt><dd>{lead.contact_email}</dd></div>
        {Number(lead.amount_paid) > 0 && (
          <>
            <div><dt>Paid to date</dt><dd>{money(lead.amount_paid)}</dd></div>
            <div><dt>Balance due</dt><dd>{money(lead.balance)}</dd></div>
          </>
        )}
      </dl>

      <table>
        <thead>
          <tr>
            <th>Product or package</th>
            <th>Qty</th>
            <th>Unit price</th>
            <th>Amount</th>
          </tr>
        </thead>
        <tbody>
          {lead.items.map((line) => (
            <tr key={line.id}>
              <td>{line.product_name}</td>
              <td>{line.quantity}</td>
              <td>{money(line.unit_price)}</td>
              <td>{money(line.line_total)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" colSpan={3}>Total</th>
            <td>{money(lead.total_value)}</td>
          </tr>
        </tfoot>
      </table>

      <p className="quotation-terms">
        Amounts are in KES. Payment is due before the products are delivered. This quotation is valid for {QUOTE_VALID_DAYS} days from the issue date.
      </p>
    </article>
  );
}
