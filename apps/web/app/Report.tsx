import type { Draft, Incident, Priority } from "./api";
import ClipPlayer from "./ClipPlayer";
import { AGENCIES, capitalise, PRIORITY, severityText, StatusBadge } from "./labels";
import { aiReason, aiSuggestion, compareWithAi } from "./review";

const CHOICES: Priority[] = ["high", "medium", "low"];

const yesNo = (value: boolean | null) => (value === null ? "Uncertain" : value ? "Yes" : "No");

type Props = {
  incident: Incident;
  draft?: Draft; // missing when the incident is locked
  onChange: (draft: Draft) => void;
};

export default function Report({ incident, draft, onChange }: Props) {
  const { priority, agencies } = draft ?? incident;
  const ai = aiSuggestion(incident);

  const facts = [
    { name: "Crash score", value: `${Math.round(incident.confidence.alert * 100)}%` },
    { name: "Time in video", value: `${incident.module_outputs.incident.timestamp.toFixed(1)} s` },
    { name: "Vehicles", value: incident.vehicle_count ?? "Unknown" },
    { name: "Severity", value: severityText(incident) },
    { name: "Obstruction", value: capitalise(incident.obstruction) },
    { name: "Fire", value: yesNo(incident.fire) },
    { name: "Smoke", value: yesNo(incident.smoke) },
    { name: "Overturned", value: yesNo(incident.overturned) },
  ];

  function toggleAgency(name: string) {
    if (!draft) return;
    const selected = AGENCIES.filter((agency) => agencies.includes(agency) !== (agency === name));
    onChange({ ...draft, agencies: selected });
  }

  return (
    <section className="rounded-lg border border-line bg-white p-6">
      <div className="flex items-center justify-between">
        <h2 className="text-[22px] font-bold">Report for incident {incident.id}</h2>
        <StatusBadge status={incident.verification_status} />
      </div>

      <div className="mt-4 grid grid-cols-[5fr_3fr] items-start gap-6">
        <ClipPlayer incident={incident} />
        <div>
          <h3 className="text-lg font-bold">What the AI found</h3>
          <dl className="mt-1.5">
            {facts.map(({ name, value }) => (
              <div key={name} className="flex justify-between py-0.75">
                <dt className="text-muted">{name}</dt>
                <dd className={`font-semibold ${value === "Yes" || value === "Severe" ? "text-danger" : ""}`}>{value}</dd>
              </div>
            ))}
          </dl>
          {/* Remove this note when the severity module is added */}
          <p className="mt-2 text-sm text-muted">
            Severity and overturned are placeholder values, so the priority and agencies may be wrong.
          </p>
        </div>
      </div>

      <div className="mt-5 border-t border-line pt-5">
        <h3 className="text-lg font-bold">Suggested response</h3>
        <div className="mt-2 flex gap-10">
          <fieldset disabled={!draft}>
            <legend className="text-[15px] text-muted">Priority</legend>
            <div className="mt-2 flex gap-5">
              {CHOICES.map((choice) => (
                <label key={choice} className="flex items-center gap-2 font-semibold">
                  <input
                    type="radio"
                    name={`priority-${incident.id}`}
                    checked={priority === choice}
                    onChange={() => draft && onChange({ ...draft, priority: choice })}
                    className="size-5 accent-primary"
                  />
                  {PRIORITY[choice].text}
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset disabled={!draft}>
            <legend className="text-[15px] text-muted">Agencies</legend>
            <div className="mt-2 flex gap-5">
              {AGENCIES.map((agency) => (
                <label key={agency} className="flex items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    checked={agencies.includes(agency)}
                    onChange={() => toggleAgency(agency)}
                    className="size-5 accent-primary"
                  />
                  {agency}
                </label>
              ))}
            </div>
          </fieldset>
        </div>
        {compareWithAi(incident, { priority, agencies }).differs && (
          <p className="mt-4">
            <span className="text-muted">AI suggested:</span> {PRIORITY[ai.priority].text}
            {ai.priority !== "review" && " priority"}, {ai.agencies.join(", ") || "no agencies"}
          </p>
        )}
        <p className="mt-4">
          <span className="text-muted">Reason:</span> {aiReason(incident)}
        </p>
      </div>
    </section>
  );
}
