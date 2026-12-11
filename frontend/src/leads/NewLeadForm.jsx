
import { useEffect, useState } from "react";
import { api } from "../api";
import { Err, money } from "../ui";
import { CompanyFields, ContactFields, EMPTY_LEAD, LeadDetailsFields } from "./LeadFields";

const BLANK_ROW = { product: "", quantity: 1 };

const COMPANY_FIELDS = [
  "company_name",
  "company_phone",
  "industry",
  "address",
];

export default function NewLeadForm({ onCreated, onCancel }) {
  const [values, setValues] = useState({ ...EMPTY_LEAD, status: "product_introduced" });
  const [comment, setComment] = useState("");
  const [rows, setRows] = useState([BLANK_ROW]);
  const [strategies, setStrategies] = useState([]);
  const [products, setProducts] = useState([]);
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);

  const loadStrategies = () => api("/strategies/").then(setStrategies);

  useEffect(() => {
    loadStrategies();
    api("/products/").then(setProducts);
  }, []);

  const change = (key, value) => setValues((v) => ({ ...v, [key]: value }));

  const setRow = (i, key, value) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, [key]: value } : r)));

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    setSaving(true);

    try {
      const leadData = { ...values };

      COMPANY_FIELDS.forEach((key) => {
        leadData[key] = leadData[key]?.trim() || "N/A";
      });

      await api("/leads/", {
        method: "POST",
        body: {
          ...leadData,
          strategy: Number(values.strategy),
          expected_close_date: values.expected_close_date || null,
          comment,
          new_items: rows
            .filter((r) => r.product)
            .map((r) => ({
              product: Number(r.product),
              quantity: Number(r.quantity) || 1,
            })),
        },
      });

      onCreated();
    } catch (x) {
      setErr(x.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="card grid" onSubmit={submit} aria-labelledby="new-lead-title">
      <h2 id="new-lead-title">New lead</h2>

      <CompanyFields values={values} onChange={change} />
      <ContactFields values={values} onChange={change} />
      <LeadDetailsFields values={values} onChange={change} strategies={strategies} detailsRequired />

      <fieldset className="panel">
        <legend><b>Products sold</b></legend>

        {rows.map((r, i) => (
          <div className="row" key={i}>
            <select
              aria-label="Product"
              value={r.product}
              required={i === 0}
              onChange={(e) => setRow(i, "product", e.target.value)}
            >
              <option value="">Select product or package</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({money(p.unit_price)})
                </option>
              ))}
            </select>

            <input
              aria-label="Quantity"
              type="number"
              min="1"
              value={r.quantity}
              onChange={(e) => setRow(i, "quantity", e.target.value)}
              className="narrow"
            />

            {rows.length > 1 && (
              <button
                type="button"
                className="ghost"
                onClick={() => setRows(rows.filter((_, j) => j !== i))}
              >
                Remove
              </button>
            )}
          </div>
        ))}

        <div className="row">
          <button
            type="button"
            className="ghost"
            onClick={() => setRows([...rows, BLANK_ROW])}
          >
            + Add another product
          </button>
          <small>At least one product is required. One payment can cover several products.</small>
        </div>
      </fieldset>

      <fieldset className="panel">
        <legend><b>Opening note</b></legend>
        <div className="fields">
          <p className="muted">
            Every new lead starts as Proposal Shared. Record the payment once it is won.
          </p>

          <label className="wide">
            <span>Current situation with this lead *</span>
            <textarea
              required
              rows={3}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </label>
        </div>
      </fieldset>

      <Err text={err} />

      <div className="row">
        <button disabled={saving}>
          {saving ? "Creating..." : "Create lead"}
        </button>
        <button type="button" className="ghost" onClick={onCancel}>
          Cancel
        </button>
        <small>You will be the sales representative in charge.</small>
      </div>
    </form>
  );
}
