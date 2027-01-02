import type { Incident } from "./api";

export const STATUS = {
  pending: { text: "Pending", style: "bg-[#ffe7b0] text-[#573900]" },
  confirmed: { text: "Confirmed", style: "bg-[#d3e5f7] text-navy" },
  modified: { text: "Modified", style: "bg-[#dfdaf5] text-[#3d2a78]" },
  rejected: { text: "Rejected", style: "bg-[#e1e6ea] text-[#3a4753]" },
};

export const PRIORITY = {
  high: { text: "High", dot: "bg-[#b3261e]" },
  medium: { text: "Medium", dot: "bg-[#f2b33d]" },
  low: { text: "Low", dot: "bg-[#5d7488]" },
  review: { text: "Needs review", dot: "bg-ink" },
};

export const AGENCIES = ["PDRM", "BOMBA", "MOH"];

export const PRIMARY_BUTTON =
  "rounded-md bg-primary font-semibold text-white hover:bg-navy disabled:cursor-not-allowed disabled:opacity-50";
export const OUTLINE_BUTTON = "rounded-md border border-field bg-white font-semibold hover:bg-page disabled:opacity-50";

export function StatusBadge({ status }: { status: Incident["verification_status"] }) {
  return (
    <span className={`rounded px-2.5 py-0.5 font-semibold ${STATUS[status].style}`}>{STATUS[status].text}</span>
  );
}

export function capitalise(text: string | null) {
  return text ? text[0].toUpperCase() + text.slice(1) : "Unknown";
}

export function severityText(incident: Incident) {
  if (!incident.severity) return "Uncertain";
  const level = capitalise(incident.severity);
  return incident.module_outputs.severity.uncertain ? `${level} (uncertain)` : level;
}

export function formatDate(timestamp: string) {
  return new Date(timestamp).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
