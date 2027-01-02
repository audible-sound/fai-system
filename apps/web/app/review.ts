import type { AgencyReason, Draft, Incident } from "./api";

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

export function decisionReasons(incident: Incident) {
  const profile = incident.module_outputs.incident_profile;
  const support = profile?.decision_support;
  // Older reports store priority, review flags and agencies in one line.
  const [priority, ...parts] = (incident.justification ?? "").split(" | ");
  const flags: string[] = [];
  const recommended: AgencyReason[] = [];
  const conditional: AgencyReason[] = [];
  for (const part of parts) {
    const match = part.match(/^(Conditional )?(.+?) — (.+)$/);
    if (match) {
      (match[1] ? conditional : recommended).push({ agency: match[2], reason: match[3] });
    } else if (part.trim()) flags.push(part);
  }
  return {
    priority: support?.priority_reason || priority,
    flags: profile?.verification?.review_flags ?? flags,
    recommended: support?.recommended_agencies ?? recommended,
    conditional: support?.conditional_agencies ?? conditional,
  };
}
