
export const EMPTY_LEAD = {
  company_name: "",
  company_email: "",
  company_phone: "",
  company_website: "",
  industry: "",
  address: "",

  contact_name: "",
  contact_title: "",
  contact_email: "",
  contact_phone: "",

  strategy: "",
  strategy_details: "",
  expected_close_date: "",
};

function Field({ label, required, wide, help, children }) {
  return (
    <label className={wide ? "wide" : undefined}>
      <span>
        {label}{required ? " *" : ""}
      </span>
      {children}
      {help && <small>{help}</small>}
    </label>
  );
}

export function CompanyFields({ values, onChange }) {
  const field = (key) => (e) => onChange(key, e.target.value);

  return (
    <fieldset className="panel">
      <legend><b>Company (Optional)</b></legend>

      <div className="fields">
        <Field label="Company name">
          <input
            value={values.company_name || ""}
            onChange={field("company_name")}
            placeholder="Enter company name (optional)"
          />
        </Field>

        <Field label="Company email">
          <input
            type="email"
            value={values.company_email || ""}
            onChange={field("company_email")}
          />
        </Field>

        <Field label="Company phone">
          <input
            type="tel"
            value={values.company_phone || ""}
            onChange={field("company_phone")}
          />
        </Field>

        <Field label="Website">
          <input
            type="url"
            placeholder="https://"
            value={values.company_website || ""}
            onChange={field("company_website")}
          />
        </Field>

        <Field label="Industry">
          <input
            value={values.industry || ""}
            onChange={field("industry")}
            placeholder="For example Banking"
          />
        </Field>

        <Field label="Address" wide>
          <textarea
            rows={2}
            value={values.address || ""}
            onChange={field("address")}
          />
        </Field>
      </div>

      <small>
        Leave company details blank if the lead is an individual.
        Empty company fields will be saved as N/A.
      </small>
    </fieldset>
  );
}

export function ContactFields({ values, onChange }) {
  const field = (key) => (e) => onChange(key, e.target.value);

  return (
    <fieldset className="panel">
      <legend><b>Contact person</b></legend>

      <div className="fields">
        <Field label="Contact name" required>
          <input
            required
            value={values.contact_name || ""}
            onChange={field("contact_name")}
          />
        </Field>

        <Field label="Job title">
          <input
            value={values.contact_title || ""}
            onChange={field("contact_title")}
          />
        </Field>

        <Field label="Contact email" required>
          <input
            type="email"
            required
            value={values.contact_email || ""}
            onChange={field("contact_email")}
          />
        </Field>

        <Field label="Contact phone">
          <input
            type="tel"
            value={values.contact_phone || ""}
            onChange={field("contact_phone")}
          />
        </Field>
      </div>
    </fieldset>
  );
}

function StrategyPicker({
  value,
  details,
  strategies,
  onChange,
  onDetailsChange,
  detailsRequired,
}) {
  const picked = strategies.find(
    (s) => String(s.id) === String(value)
  );

  const name = picked ? picked.name : "";

  return (
    <>
      <div className="wide">
        <label className="inline">
          <span>Lead source *</span>

          <select
            required
            value={value || ""}
            onChange={(e) => onChange(e.target.value)}
          >
            <option value="">Select lead source</option>

            {strategies.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>

        <small>Managers add lead sources.</small>
      </div>

      {picked && (
        <Field
          label={`More about this lead source (${name})`}
          required={detailsRequired}
          wide
          help="Say how, when and where the lead came from. For a fair, give the fair name, the date, the place and who you met."
        >
          <textarea
            rows={3}
            required={detailsRequired}
            value={details || ""}
            onChange={(e) => onDetailsChange(e.target.value)}
            placeholder={`For example: how, when and where you found this lead through ${name}`}
          />
        </Field>
      )}
    </>
  );
}

export function LeadDetailsFields({
  values,
  onChange,
  strategies,
  detailsRequired = false,
}) {
  return (
    <fieldset className="panel">
      <legend><b>Lead details</b></legend>

      <div className="fields">
        <StrategyPicker
          value={values.strategy || ""}
          details={values.strategy_details || ""}
          strategies={strategies}
          detailsRequired={detailsRequired}
          onChange={(v) => onChange("strategy", v)}
          onDetailsChange={(v) =>
            onChange("strategy_details", v)
          }
        />

        <Field label="Expected close date">
          <input
            type="date"
            value={values.expected_close_date || ""}
            onChange={(e) =>
              onChange("expected_close_date", e.target.value)
            }
          />
        </Field>
      </div>
    </fieldset>
  );
}
