import { useState } from "react";
import { errorText, reviewIncident, type Draft, type Incident } from "./api";
import { OUTLINE_BUTTON, PRIMARY_BUTTON } from "./labels";
import { compareWithAi } from "./review";

const RESULT = {
  pending: "",
  confirmed: "Confirmed as a real accident.",
  modified: "Confirmed with changes.",
  rejected: "Rejected as a false alarm.",
};

type Props = {
  incident: Incident;
  draft?: Draft; // missing when the incident is locked
  nextPending?: Incident;
  onChange: (draft?: Draft) => void;
  onEdit: () => void;
  onSaved: (incident: Incident) => void;
  onOpen: (incidentId: number) => void;
};

export default function Decision({ incident, draft, nextPending, onChange, onEdit, onSaved, onOpen }: Props) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const changed = draft && compareWithAi(incident, draft).changed;

  async function save(decision: "confirm" | "modify" | "reject", draft: Draft) {
    setSaving(true);
    setError("");
    try {
      onSaved(await reviewIncident(incident.id, decision, draft));
    } catch (error) {
      setError(errorText(error, "The decision could not be saved. Try again."));
    }
    setSaving(false);
  }

  return (
    <section className="rounded-lg border border-line bg-white p-5">
      <h2 className="text-lg font-bold">Your decision for incident {incident.id}</h2>
      {!draft && (
        <>
          <p className="mt-2 font-semibold">{RESULT[incident.verification_status]}</p>
          {incident.note && (
            <p className="mt-2 wrap-break-word whitespace-pre-line">
              <span className="text-muted">Note:</span> {incident.note}
            </p>
          )}
          <button type="button" onClick={onEdit} className={`${OUTLINE_BUTTON} mt-4 h-12 w-full`}>
            Change decision
          </button>
          {nextPending && (
            <div className="mt-4 border-t border-line pt-4">
              <p>Incident {nextPending.id} in this video still needs a review.</p>
              <button
                type="button"
                onClick={() => onOpen(nextPending.id)}
                className={`${PRIMARY_BUTTON} mt-3 h-12 w-full`}
              >
                Open incident {nextPending.id}
              </button>
            </div>
          )}
        </>
      )}
      {draft && (
        <>
          <p className="mt-2 text-muted">
            {draft.priority === "review"
              ? "Watch the clip. The AI could not decide the priority, so choose one in the report."
              : "Watch the clip. If needed, change the priority or agencies in the report."}
          </p>
          <label className="mt-3 block text-[15px] font-semibold">
            Note (optional)
            <textarea
              value={draft.note}
              onChange={(event) => onChange({ ...draft, note: event.target.value })}
              disabled={saving}
              className="mt-1.5 block h-22 w-full rounded-md border border-field px-3 py-2 text-base font-normal"
            />
          </label>
          <button
            type="button"
            onClick={() => save(changed ? "modify" : "confirm", draft)}
            disabled={saving || draft.priority === "review"}
            className={`${PRIMARY_BUTTON} mt-3 h-12 w-full`}
          >
            {changed ? "Confirm with changes" : "Confirm accident"}
          </button>
          <button
            type="button"
            onClick={() => save("reject", draft)}
            disabled={saving}
            className="mt-3 h-12 w-full rounded-md border border-danger bg-white font-semibold text-danger hover:bg-[#fbeeed] disabled:opacity-50"
          >
            Reject as false alarm
          </button>
          {incident.verification_status !== "pending" && (
            <button
              type="button"
              onClick={() => onChange()}
              disabled={saving}
              className="mt-3 w-full font-semibold text-primary hover:underline"
            >
              Keep the current decision
            </button>
          )}
          {error && (
            <p role="alert" className="mt-3 font-medium text-danger">
              {error}
            </p>
          )}
        </>
      )}
    </section>
  );
}
