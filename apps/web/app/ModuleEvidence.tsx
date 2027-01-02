import type { Incident } from "./api";
import { capitalise } from "./labels";

function confidence(score?: number | null) {
  return score == null ? "" : ` (${Math.round(score * 100)}% confidence)`;
}

export default function ModuleEvidence({ incident }: { incident: Incident }) {
  const { alert, severity, fire_smoke, obstruction, incident_profile } = incident.module_outputs;
  const road = obstruction ?? incident_profile?.obstruction;
  const evidence = road?.evidence ?? {};

  function hazard(name: "fire" | "smoke") {
    if (!fire_smoke?.boxes) return;
    const hits = fire_smoke.boxes.filter((box) => box.class === name);
    const count = new Set(hits.map((box) => box.timestamp)).size;
    if (!count) return "No detections in the sampled frames.";
    const score = fire_smoke[`${name}_confidence`];
    const peak = score == null ? "" : ` · Peak confidence ${Math.round(score * 100)}%`;
    const uncertain = incident[name] === null ? " · Too few frames to confirm" : "";
    return `Detected in ${count} sampled ${count === 1 ? "frame" : "frames"}${peak}${uncertain}`;
  }

  const rows = [
    ["Accident detection", alert && (alert.track_id == null
      ? "The crash detector triggered a backup alert without a tracked vehicle."
      : `The crash score for the tracked ${alert.class || "vehicle"} exceeded the alert threshold.`)],
    ["Severity", severity.reason && severity.reason + confidence(severity.confidence)],
    ["Obstruction", road?.justification, road?.geometry_reason,
      road?.passage_evidence && `Passage evidence — ${road.passage_evidence}`,
      ...Object.entries(evidence).flatMap(([lane, reasons]) =>
        Array.isArray(reasons) && typeof reasons[0] === "string"
          ? reasons.map((reason) => `Lane ${lane} — ${reason}`) : []),
      typeof evidence.dwell_s === "number" && `Stationary for ${evidence.dwell_s.toFixed(1)} s`,
      typeof evidence.nearby_crossings === "number" && `Nearby crossings — ${evidence.nearby_crossings}`],
    ["Fire", hazard("fire")],
    ["Smoke", hazard("smoke")],
  ] as const;

  return (
    <div className="mt-5 border-t border-line pt-4">
      <h3 className="text-lg font-bold">Evidence by module</h3>
      <dl className="mt-2 divide-y divide-line text-[15px]">
        {rows.map(([name, ...details]) => (
          <div key={name} className="grid gap-1 py-2 sm:grid-cols-[11rem_1fr]">
            <dt className="font-semibold">{name}</dt>
            <dd className="text-muted">
              {details.some(Boolean) ? details.map((line) =>
                line && <p key={line}>{capitalise(line)}</p>
              ) : "No evidence recorded."}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
