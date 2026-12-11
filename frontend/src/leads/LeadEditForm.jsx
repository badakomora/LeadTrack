import { useState } from "react";
import { CompanyFields, ContactFields, LeadDetailsFields } from "./LeadFields";

function formValuesOf(lead) {
  return {
    company_name: lead.company_name,
    company_email: lead.company_email,
    company_phone: lead.company_phone,
    company_website: lead.company_website,
    industry: lead.industry,
    address: lead.address,
    contact_name: lead.contact_name,
    contact_title: lead.contact_title,
    contact_email: lead.contact_email,
    contact_phone: lead.contact_phone,
    strategy: String(lead.strategy),
    strategy_details: lead.strategy_details || "",
    expected_close_date: lead.expected_close_date || "",
  };
}

export default function LeadEditForm({ lead, strategies, onSave, onCancel }) {
  const [values, setValues] = useState(() => formValuesOf(lead));
  const change = (key, value) => setValues((v) => ({ ...v, [key]: value }));

  const submit = (e) => {
    e.preventDefault();
    onSave({ ...values, strategy: Number(values.strategy), expected_close_date: values.expected_close_date || null });
  };

  return (
    <form className="panel grid" onSubmit={submit}>
      <CompanyFields values={values} onChange={change} />
      <ContactFields values={values} onChange={change} />
      <LeadDetailsFields values={values} onChange={change} strategies={strategies} />
      <div className="row">
        <button>Save details</button>
        <button type="button" className="ghost" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}
