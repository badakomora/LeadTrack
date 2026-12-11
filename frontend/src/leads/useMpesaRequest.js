import { useEffect, useRef, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { api } from "../api";

const POLL_MS = 3000;

// The state of one M-Pesa prompt. While it is pending it is polled; onSettled runs once, when it becomes final.
export function useMpesaRequest(leadId, request, onSettled) {
  const { data } = useSWR(request ? `/leads/${leadId}/mpesa/${request.id}/` : null, api, {
    fallbackData: request,
    refreshInterval: (latest) => (latest?.status === "pending" ? POLL_MS : 0),
  });
  const waiting = useRef(false);

  useEffect(() => {
    if (data?.status === "pending") waiting.current = true; // also true for a prompt sent after this hook mounted
    else if (waiting.current && data) {
      waiting.current = false;
      onSettled?.(data);
    }
  }, [data, onSettled]);

  return data ?? request;
}

// The Refresh and Send again buttons.
//   refresh(request): asks Safaricom for the answer right now (GET .../mpesa/<id>/?refresh=1) and updates the shown state.
//   resend(request):  POST .../mpesa/<id>/resend/ sends the same amount to the same phone again, once the earlier prompt
//                     has ended without a payment. The server refuses while the first prompt could still be paid.
// Both resolve to the prompt, or undefined after setting `error`.
export function useMpesaActions(leadId, onChanged) {
  const { mutate } = useSWRConfig();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = async (work) => {
    setBusy(true);
    setError("");
    try {
      return await work();
    } catch (x) {
      setError(x.message);
    } finally {
      setBusy(false);
    }
  };

  const refresh = (request) =>
    run(async () => {
      const key = `/leads/${leadId}/mpesa/${request.id}/`;
      const latest = await api(`${key}?refresh=1`);
      await mutate(key, latest, { revalidate: false });
      return latest;
    });

  const resend = (request) =>
    run(async () => {
      const created = await api(`/leads/${leadId}/mpesa/${request.id}/resend/`, { method: "POST" });
      onChanged?.(created);
      return created;
    });

  return { busy, error, refresh, resend, clearError: () => setError("") };
}
