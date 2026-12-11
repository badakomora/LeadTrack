import Crud from "../Crud";

export default function Settings() {
  return (
    <>
      <Crud
        title="Lead sources"
        noun="lead source"
        path="/strategies/"
        note="Where leads come from (for example Through Ads, Referral, LinkedIn). Managers add them here; representatives choose one when they create a lead and put the details, such as the fair name and date, in the opening note. A lead source already used on a lead cannot be deleted; untick Active instead."
        blank={{ name: "", active: true }}
        fields={[
          { key: "name", label: "Name", required: true },
          { key: "active", label: "Active (offered on new leads)", type: "checkbox" },
        ]}
        columns={[
          { label: "Name", render: (r) => r.name },
          { label: "Active", render: (r) => (r.active ? "Yes" : "No") },
        ]}
      />
      <Crud
        title="Product categories"
        noun="product category"
        path="/categories/"
        note="Groups products (for example Award, Speaking Slot or Exhibition). Managers add, rename and deactivate categories here. A category that a product already uses cannot be deleted; untick Active instead."
        blank={{ name: "", active: true }}
        fields={[
          { key: "name", label: "Name", required: true },
          { key: "active", label: "Active (offered for products)", type: "checkbox" },
        ]}
        columns={[
          { label: "Name", render: (r) => r.name },
          { label: "Active", render: (r) => (r.active ? "Yes" : "No") },
        ]}
      />
    </>
  );
}
