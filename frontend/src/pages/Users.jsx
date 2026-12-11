import { useState } from "react";
import Crud from "../Crud";
import { fdatetime } from "../ui";

const ROLES = [["rep", "Sales representative"], ["admin", "Manager"]];

export default function Users() {
  const [f, setF] = useState({ q: "", role: "", active: "" });
  const query = "?" + new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <>
      <section className="card">
        <h2>Find users</h2>
        <div className="row">
          <label className="inline"><span>Search</span><input value={f.q} onChange={set("q")} placeholder="Name, username or email" /></label>
          <label className="inline"><span>Role</span><select value={f.role} onChange={set("role")}><option value="">All</option>{ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label className="inline"><span>Status</span><select value={f.active} onChange={set("active")}><option value="">All</option><option value="1">Active</option><option value="0">Inactive</option></select></label>
        </div>
      </section>
      <Crud
        title="Users" noun="user" path="/users/" query={query}
        note="Add each sales representative (and any other manager) with their own login. People who have worked on leads cannot be deleted because their history must stay; untick Active to stop them signing in."
        blank={{ username: "", first_name: "", last_name: "", email: "", role: "rep", password: "", is_active: true }}
        fields={[
          { key: "username", label: "Username (they sign in with this)", required: true },
          { key: "first_name", label: "First name", required: true },
          { key: "last_name", label: "Last name", required: true },
          { key: "email", label: "Email", type: "email", required: true },
          { key: "role", label: "Role", type: "select", options: ROLES, required: true },
          { key: "password", label: "Password", type: "password", required: true, requiredOnCreateOnly: true, help: "At least 10 characters. When editing, fill this in only to reset the password." },
          { key: "is_active", label: "Active (can sign in)", type: "checkbox" },
        ]}
        toBody={(form) => { const { has_activity, last_login, date_joined, id, ...body } = form; if (!body.password) delete body.password; return body; }}
        columns={[
          { label: "Username", render: (r) => r.username },
          { label: "Name", render: (r) => `${r.first_name} ${r.last_name}` },
          { label: "Email", render: (r) => r.email },
          { label: "Role", render: (r) => (r.role === "admin" ? "Manager" : "Sales representative") },
          { label: "Active", render: (r) => (r.is_active ? "Yes" : "No") },
          { label: "Last sign-in", render: (r) => fdatetime(r.last_login) || "Never" },
        ]}
      />
    </>
  );
}
