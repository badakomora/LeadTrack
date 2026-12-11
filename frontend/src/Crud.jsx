
import { useEffect, useState } from "react";
import { api } from "./api";
import { Err } from "./ui";

export default function Crud({
  title,
  path,
  query = "",
  fields,
  columns,
  blank,
  toBody,
  note,
  noun = "record"
}) {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const load = () =>
    api(`${path}${query}`)
      .then((d) => setRows(d.results || d))
      .catch((x) => setErr(x.message));

  useEffect(() => {
    load();
  }, [path, query]);

  const set = (k, v) => setForm({ ...form, [k]: v });

  const save = async (e) => {
    e.preventDefault();
    setErr("");
    setMsg("");

    try {
      const body = toBody ? toBody(form) : form;

      if (form.id) {
        await api(`${path}${form.id}/`, {
          method: "PATCH",
          body
        });
      } else {
        await api(path, {
          method: "POST",
          body
        });
      }

      setMsg(`${form.id ? "Changes saved" : `New ${noun} added`}.`);
      setForm(null);
      setShowPassword(false);
      load();
    } catch (x) {
      setErr(x.message);
    }
  };

  const remove = async (r) => {
    if (!confirm(`Delete this ${noun}? This cannot be undone.`)) return;

    setErr("");
    setMsg("");

    try {
      await api(`${path}${r.id}/`, { method: "DELETE" });
      setMsg(`${noun[0].toUpperCase()}${noun.slice(1)} deleted.`);
      load();
    } catch (x) {
      setErr(x.message);
    }
  };

  return (
    <section className="card">
      <div className="row between">
        <h2>{title}</h2>
        <button
          onClick={() => {
            setErr("");
            setMsg("");
            setShowPassword(false);
            setForm({ ...blank });
          }}
        >
          Add {noun}
        </button>
      </div>

      {note && <p className="muted">{note}</p>}

      <Err text={err} />

      {msg && <p className="ok" role="status">{msg}</p>}

      {form && (
        <form className="panel grid" onSubmit={save}>
          <h3>{form.id ? `Edit ${noun}` : `New ${noun}`}</h3>

          <div className="fields">
            {fields.map((f) => (
              <label
                key={f.key}
                className={f.type === "checkbox" ? "check" : ""}
              >
                <span>
                  {f.label}
                  {f.required && !(f.requiredOnCreateOnly && form.id)
                    ? " *"
                    : ""}
                </span>

                {f.type === "select" ? (
                  <select
                    value={form[f.key] ?? ""}
                    onChange={(e) => set(f.key, e.target.value)}
                    required={f.required}
                  >
                    <option value="">Select</option>
                    {f.options.map(([v, l]) => (
                      <option key={v} value={v}>{l}</option>
                    ))}
                  </select>
                ) : f.type === "checkbox" ? (
                  <input
                    type="checkbox"
                    checked={!!form[f.key]}
                    onChange={(e) => set(f.key, e.target.checked)}
                  />
                ) : f.type === "password" ? (
                  <>
                    <input
                      type={showPassword ? "text" : "password"}
                      value={form[f.key] ?? ""}
                      onChange={(e) => set(f.key, e.target.value)}
                      required={f.required && !(f.requiredOnCreateOnly && form.id)}
                      autoComplete="new-password"
                      placeholder={
                        form.id
                          ? "Leave blank to keep the current password"
                          : f.placeholder || ""
                      }
                    />

                    <label className="check">
                      <input
                        type="checkbox"
                        checked={showPassword}
                        onChange={(e) => setShowPassword(e.target.checked)}
                      />
                      <span>Show Password</span>
                    </label>
                  </>
                ) : (
                  <input
                    type={f.type || "text"}
                    step={f.step}
                    value={form[f.key] ?? ""}
                    onChange={(e) => set(f.key, e.target.value)}
                    required={f.required && !(f.requiredOnCreateOnly && form.id)}
                  />
                )}

                {f.help && <small>{f.help}</small>}
              </label>
            ))}
          </div>

          <div className="row">
            <button type="submit">Save</button>
            <button
              type="button"
              className="ghost"
              onClick={() => {
                setForm(null);
                setShowPassword(false);
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="scroll">
        <table>
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.label}>{c.label}</th>
              ))}
              <th></th>
            </tr>
          </thead>

          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                {columns.map((c) => (
                  <td key={c.label}>{c.render(r)}</td>
                ))}

                <td className="actions">
                  <button
                    className="ghost"
                    onClick={() => {
                      setErr("");
                      setMsg("");
                      setShowPassword(false);
                      setForm({ ...r });
                    }}
                  >
                    Edit
                  </button>

                  <button
                    className="danger"
                    onClick={() => remove(r)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}

            {rows.length === 0 && (
              <tr>
                <td colSpan={columns.length + 1} className="muted">
                  Nothing here yet. Use Add {noun}.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
