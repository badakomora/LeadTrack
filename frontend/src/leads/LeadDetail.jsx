import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Err, Pill, money } from "../ui";
import LeadCommission from "./LeadCommission";
import LeadEditForm from "./LeadEditForm";
import LeadFacts from "./LeadFacts";
import LeadHistory from "./LeadHistory";
import LeadPayments from "./LeadPayments";
import LeadProducts from "./LeadProducts";
import LeadQuotation from "./LeadQuotation";
import LeadUpdate from "./LeadUpdate";

const emptyDraft = () => ({ add: [], update: {}, remove: [] });

const itemChanges = (draft) => ({
  add: draft.add.map(({ product, quantity }) => ({ product, quantity })),
  update: Object.entries(draft.update).map(([item, change]) => ({ item: Number(item), ...change })),
  remove: draft.remove,
});

const pendingChangeCount = (draft) => draft.add.length + Object.keys(draft.update).length + draft.remove.length;

function commissionMessage(lead) {
  if (lead.commission_splits.length === 0) return `Commission split cleared for ${lead.reference_id}.`;
  const shares = lead.commission_splits.map((s) => `${s.rep_name} ${Number(s.percent)}% (${money(s.amount)})`).join(", ");
  const assigned = lead.status === "commissioned" ? " The lead is now Commission Assigned." : "";
  return `Commission saved for ${lead.reference_id}: ${shares}. Total ${money(lead.commission_total)}.${assigned}`;
}

export default function LeadDetail({ id, me, onChange, onClose }) {
  const isManager = me.role === "admin";
  const [lead, setLead] = useState(null);
  const [products, setProducts] = useState([]);
  const [reps, setReps] = useState([]);
  const [strategies, setStrategies] = useState([]);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(emptyDraft);
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);
  const saveInFlight = useRef(false);

  const loadLead = () => api(`/leads/${id}/`).then(setLead).catch((x) => setErr(x.message));
  const loadStrategies = () => api("/strategies/").then(setStrategies);

  useEffect(() => {
    setLead(null);
    setEditing(false);
    setDraft(emptyDraft());
    setNotice("");
    loadLead();
    loadStrategies();
    api("/products/").then(setProducts);
    if (isManager) api("/users/?role=rep&active=1").then(setReps);
  }, [id]);

  // Every save returns the lead as the server now has it; success reports back so the list refreshes.
  // A save still in flight blocks another, so a second click cannot send the same changes again.
  const mutate = async (request) => {
    if (saveInFlight.current) return false;
    saveInFlight.current = true;
    setSaving(true);
    setErr("");
    setNotice("");
    try {
      const updated = await request();
      setLead(updated);
      setEditing(false);
      onChange();
      return updated;
    } catch (x) {
      setErr(x.message);
      return false;
    } finally {
      saveInFlight.current = false;
      setSaving(false);
    }
  };

  // One save for everything staged on an active lead: product lines, status, money received and the comment.
  const submitUpdate = async ({ status, comment, payment }) => {
    const saved = await mutate(() => api(`/leads/${id}/save-changes/`, {
      method: "POST",
      body: { status, comment, payment, items: itemChanges(draft) },
    }));
    if (saved) setDraft(emptyDraft());
    return saved;
  };

  const saveCommission = async (splits) => {
    const saved = await mutate(() => api(`/leads/${id}/commission/`, { method: "POST", body: { splits } }));
    if (saved) setNotice(commissionMessage(saved));
  };

  const refreshAfterPayment = () => {
    loadLead();
    onChange();
  };

  const deleteLead = async () => {
    if (!confirm(`Delete lead ${lead.reference_id} permanently? Its history is deleted too.`)) return;
    setErr("");
    try {
      await api(`/leads/${id}/`, { method: "DELETE" });
      onChange();
      onClose();
    } catch (x) {
      setErr(x.message);
    }
  };

  if (!lead) {
    return <section className="card">{err ? <Err text={err} /> : <p className="muted">Loading lead...</p>}</section>;
  }

  return (
    <section className="card detail" aria-labelledby="lead-detail-title">
      <div className="row between">
        <h2 id="lead-detail-title">{lead.reference_id} · {lead.company_name}</h2>
        <button className="ghost" onClick={onClose}>Close</button>
      </div>

      <p>
        <Pill status={lead.status} /> Value <b>{money(lead.total_value)}</b>
      </p>

      <Err text={err} />

      {editing ? (
        <LeadEditForm
          lead={lead}
          strategies={strategies}
          onSave={(body) => mutate(() => api(`/leads/${id}/`, { method: "PATCH", body }))}
          onCancel={() => setEditing(false)}
        />
      ) : (
        <LeadFacts lead={lead} />
      )}

      {lead.is_mine && lead.can_update && !editing && (
        <div>
          <button className="ghost" onClick={() => setEditing(true)}>Edit lead details</button>
        </div>
      )}

      {isManager && <LeadCommission lead={lead} reps={reps} message={notice} onSave={saveCommission} />}

      <LeadProducts
        lead={lead}
        products={products}
        canChange={lead.can_update}
        draft={draft}
        onDraftChange={setDraft}
      />
      
      {lead.quotation_available && (
        <LeadQuotation
          lead={lead}
          onMarkSent={() => mutate(() => api(`/leads/${id}/quotation-sent/`, { method: "POST" }))}
        />
      )}

      <LeadPayments lead={lead} onRecorded={refreshAfterPayment} />

      <LeadUpdate
        lead={lead}
        isManager={isManager}
        pendingChangeCount={pendingChangeCount(draft)}
        saving={saving}
        onSubmit={submitUpdate}
      />

      
      <LeadHistory lead={lead} />

      {isManager && (
        <div className="row">
          <button className="danger" onClick={deleteLead}>Delete lead</button>
        </div>
      )}
    </section>
  );
}
