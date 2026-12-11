import { useState } from "react";
import { Err, money } from "../ui";

const EMPTY_NEW_LINE = { product: "", quantity: 1 };

const omitKey = (object, key) => Object.fromEntries(Object.entries(object).filter(([k]) => Number(k) !== key));

export default function LeadProducts({ lead, products, canChange, draft, onDraftChange }) {
  const [newLine, setNewLine] = useState(EMPTY_NEW_LINE);
  const [err, setErr] = useState("");

  const addLine = () => {
    const product = products.find((p) => String(p.id) === newLine.product);
    if (!product) {
      setErr("Choose a product first.");
      return;
    }
    setErr("");
    onDraftChange({
      ...draft,
      add: [...draft.add, { product: product.id, name: product.name, unit_price: product.unit_price, quantity: Math.max(1, Number(newLine.quantity) || 1) }],
    });
    setNewLine(EMPTY_NEW_LINE);
  };

  const currentValues = (line) => draft.update[line.id] ?? { quantity: String(line.quantity), unit_price: String(line.unit_price) };

  const editLine = (line, field, value) =>
    onDraftChange({ ...draft, update: { ...draft.update, [line.id]: { ...currentValues(line), [field]: value } } });

  const removeLine = (line) =>
    onDraftChange({ ...draft, remove: [...draft.remove, line.id], update: omitKey(draft.update, line.id) });

  const undoRemoveLine = (line) => onDraftChange({ ...draft, remove: draft.remove.filter((id) => id !== line.id) });

  const cancelNewLine = (index) => onDraftChange({ ...draft, add: draft.add.filter((_, i) => i !== index) });

  return (
    <section>
      <h3>Products sold</h3>
      <Err text={err} />
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th>Qty</th>
              <th>Price</th>
              <th>Total</th>
              <th>Added by</th>
              {canChange && <th>Change</th>}
            </tr>
          </thead>
          <tbody>
            {lead.items.map((line) => {
              const removing = draft.remove.includes(line.id);
              const editable = canChange && line.is_mine && !removing;
              const values = currentValues(line);
              return (
                <tr key={line.id} className={removing ? "muted" : undefined}>
                  <td>{line.product_name}</td>
                  <td>
                    {editable ? (
                      <input aria-label={`Quantity of ${line.product_name}`} type="number" min="1" className="narrow" value={values.quantity}
                        onChange={(e) => editLine(line, "quantity", e.target.value)} />
                    ) : (
                      line.quantity
                    )}
                  </td>
                  <td>
                    {editable ? (
                      <input aria-label={`Unit price of ${line.product_name}`} type="number" min="0" step="0.01" className="narrow" value={values.unit_price}
                        onChange={(e) => editLine(line, "unit_price", e.target.value)} />
                    ) : (
                      money(line.unit_price)
                    )}
                  </td>
                  <td>{money(editable ? Number(values.quantity) * Number(values.unit_price) : line.line_total)}</td>
                  <td>{line.added_by_name}</td>
                  {canChange && (
                    <td className="actions">
                      {removing && (
                        <button type="button" className="link" onClick={() => undoRemoveLine(line)}>Undo removing {line.product_name}</button>
                      )}
                      {editable && (
                        <>
                          <button type="button" className="link" onClick={() => removeLine(line)}>Remove {line.product_name}</button>
                          {draft.update[line.id] && <small className="muted">Changed, not saved yet</small>}
                        </>
                      )}
                      {removing && <small className="muted">Removed when saved</small>}
                    </td>
                  )}
                </tr>
              );
            })}
            {draft.add.map((line, index) => (
              <tr key={`new-${line.product}-${index}`}>
                <td>{line.name}</td>
                <td>{line.quantity}</td>
                <td>{money(line.unit_price)}</td>
                <td>{money(Number(line.unit_price) * line.quantity)}</td>
                <td>You</td>
                {canChange && (
                  <td className="actions">
                    <small className="muted">Added when saved</small>
                    <button type="button" className="link" onClick={() => cancelNewLine(index)}>Cancel adding {line.name}</button>
                  </td>
                )}
              </tr>
            ))}
            {lead.items.length === 0 && draft.add.length === 0 && (
              <tr>
                <td colSpan={canChange ? 6 : 5} className="muted">No product added yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {canChange && (
        <div className="row">
          <select aria-label="Product" value={newLine.product} onChange={(e) => setNewLine({ ...newLine, product: e.target.value })}>
            <option value="">Select product or package</option>
            {products.map((p) => (
              <option key={p.id} value={p.id}>{p.name} ({money(p.unit_price)})</option>
            ))}
          </select>
          <input aria-label="Quantity" type="number" min="1" value={newLine.quantity} onChange={(e) => setNewLine({ ...newLine, quantity: e.target.value })} className="narrow" />
          <button type="button" onClick={addLine}>Add product</button>
          <small className="muted">Saved with Comment changes and update lead.</small>
        </div>
      )}
    </section>
  );
}
