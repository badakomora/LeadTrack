import { useEffect, useState } from "react";
import { api } from "../api";
import Crud from "../Crud";
import { money } from "../ui";

export default function Products() {
  const [categories, setCategories] = useState([]);

  useEffect(() => {
    api("/categories/").then(setCategories).catch(() => setCategories([]));
  }, []);

  const categoryOptions = categories.map((c) => [c.id, c.active ? c.name : `${c.name} (inactive)`]);

  return (
    <Crud
      title="Products and packages" noun="product" path="/products/"
      note="Representatives pick from the active products when they create or update a lead. A price change applies to new product lines only; existing leads keep the price they were agreed at. A product that is already on a lead cannot be deleted; untick Active instead."
      blank={{ name: "", category: "", unit_price: "", active: true }}
      fields={[
        { key: "name", label: "Name", required: true },
        { key: "category", label: "Category", type: "select", options: categoryOptions, required: true, help: "Categories are managed in Settings." },
        { key: "unit_price", label: "List price (KES)", type: "number", step: "0.01", required: true },
        { key: "active", label: "Active (offered to representatives)", type: "checkbox" },
      ]}
      toBody={({ category_name, ...body }) => body}
      columns={[
        { label: "Name", render: (r) => r.name },
        { label: "Category", render: (r) => r.category_name },
        { label: "List price", render: (r) => money(r.unit_price) },
        { label: "Active", render: (r) => (r.active ? "Yes" : "No") },
      ]}
    />
  );
}
