import { fdatetime, money } from "../ui";
import { useMpesaActions, useMpesaRequest } from "./useMpesaRequest";

const PILL = { pending: "pending_payment", succeeded: "completed", review: "partially_won", failed: "cancelled", cancelled: "cancelled" };

export const displayPhone = (phone) => `+${phone.slice(0, 3)} ${phone.slice(3, 6)} ${phone.slice(6, 9)} ${phone.slice(9)}`;

export function MpesaStatus({ request }) {
  return <span className={`pill ${PILL[request.status]}`}>{request.status_label}</span>;
}

// Refresh for a prompt that is waiting; Send again for the newest prompt when the lead still owes money.
function RowActions({ lead, request, latest, onChanged }) {
  const { busy, error, refresh, resend } = useMpesaActions(lead.id, onChanged);
  const pending = request.status === "pending";
  const canSendAgain = latest && lead.can_update && Number(lead.balance) > 0 && ["pending", "failed", "cancelled"].includes(request.status);
  if (!pending && !canSendAgain) return null;
  return (
    <div className="row">
      {pending && <button className="ghost small" disabled={busy} onClick={() => refresh(request)}>Refresh</button>}
      {canSendAgain && <button className="ghost small" disabled={busy} onClick={() => resend(request)}>Send again</button>}
      {error && <small className="error" role="alert">{error}</small>}
    </div>
  );
}

function RequestRow({ request, actions }) {
  return (
    <tr>
      <td>{fdatetime(request.created_at)}</td>
      <td>{displayPhone(request.phone)}</td>
      <td>{money(request.amount)}</td>
      <td><MpesaStatus request={request} /></td>
      <td>{request.mpesa_receipt || "None yet"}</td>
      <td>{actions}</td>
    </tr>
  );
}

function WaitingRow({ lead, request, latest, onSettled }) {
  const current = useMpesaRequest(lead.id, request, onSettled);
  return <RequestRow request={current} actions={<RowActions lead={lead} request={current} latest={latest} onChanged={onSettled} />} />;
}

export default function MpesaRequests({ lead, onSettled }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr><th>Requested</th><th>Phone</th><th>Amount</th><th>Status</th><th>Receipt</th><th>Actions</th></tr>
        </thead>
        <tbody>
          {lead.mpesa_requests.map((request, index) =>
            request.status === "pending" ? (
              <WaitingRow key={request.id} lead={lead} request={request} latest={index === 0} onSettled={onSettled} />
            ) : (
              <RequestRow
                key={request.id}
                request={request}
                actions={<RowActions lead={lead} request={request} latest={index === 0} onChanged={onSettled} />}
              />
            ),
          )}
        </tbody>
      </table>
    </div>
  );
}
