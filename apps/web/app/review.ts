import type { Draft, Incident } from "./api";

export function aiSuggestion(incident: Incident) {
  return {
    priority: incident.ai_priority ?? incident.priority,
    agencies: incident.ai_agencies ?? incident.agencies,
  };
}

export function compareWithAi(incident: Incident, values: Pick<Draft, "priority" | "agencies">) {
  const ai = aiSuggestion(incident);
  const sameAgencies = [...ai.agencies].sort().join() === [...values.agencies].sort().join();
  const samePriority = ai.priority === values.priority;
  return {
    differs: !sameAgencies || !samePriority,
    // Choosing a priority when the AI gave none is not a change
    changed: !sameAgencies || (!samePriority && ai.priority !== "review"),
  };
}

export function aiReason(incident: Incident) {
  const profile = incident.module_outputs.incident_profile;
  if (!profile) return incident.justification;
  return [profile.decision_support.priority_reason, ...profile.verification.review_flags]
    .map((text) => text[0].toUpperCase() + text.slice(1).replace(/\.$/, "") + ".")
    .join(" ");
}
