import Link from "next/link";
import type { Incident } from "./api";
import { formatDate, OUTLINE_BUTTON, PRIMARY_BUTTON, PRIORITY, severityText, StatusBadge } from "./labels";

const COLUMNS = [
  { name: "Video", width: "w-[23%]" },
  { name: "Incident", width: "w-[10%]" },
  { name: "Priority", width: "w-[12%]" },
  { name: "Severity", width: "w-[11%]" },
  { name: "Agencies", width: "w-[18%]" },
  { name: "Status", width: "w-[13%]" },
  { name: "Action", width: "w-[13%]" },
];

const CELL = "border-t border-line px-4 pt-3.5 pb-2.5";

type Props = {
  all: Incident[]; // the reviewed count includes incidents that the filter hides
  shown: Incident[];
};

export default function IncidentTable({ all, shown }: Props) {
  const videoIds = [...new Set(shown.map((incident) => incident.video_id))].sort((a, b) => b - a);

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-white">
      <table className="w-full table-fixed text-left">
        <thead>
          <tr className="h-12 text-[15px] text-muted">
            {COLUMNS.map((column) => (
              <th key={column.name} className={`${column.width} px-4 font-semibold`}>
                {column.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {videoIds.length === 0 && (
            <tr>
              <td colSpan={COLUMNS.length} className="border-t border-line p-4 text-muted">
                No incidents with this status.
              </td>
            </tr>
          )}
          {videoIds.map((videoId) => {
            const inVideo = (incident: Incident) => incident.video_id === videoId;
            const rows = shown.filter(inVideo).sort((a, b) => a.id - b.id);
            const total = all.filter(inVideo);
            const reviewed = total.filter((incident) => incident.verification_status !== "pending");
            return rows.map((incident, index) => (
              <tr key={incident.id} className="align-top">
                {index === 0 && (
                  <td rowSpan={rows.length} className={CELL}>
                    <p className="font-semibold">
                      Video {videoId}, {incident.camera_id}
                    </p>
                    <p className="text-muted">{formatDate(incident.timestamp)}</p>
                    {total.length > 1 && (
                      <p className="mt-3 text-muted">
                        {reviewed.length} of {total.length} reviewed
                      </p>
                    )}
                  </td>
                )}
                <td className={`${CELL} font-semibold`}>{incident.id}</td>
                <td className={`${CELL} font-semibold`}>
                  <span className={`mr-2 inline-block size-2.5 rounded-full ${PRIORITY[incident.priority].dot}`} />
                  {PRIORITY[incident.priority].text}
                </td>
                <td className={CELL}>{severityText(incident)}</td>
                <td className={CELL}>{incident.agencies.join(", ") || "None"}</td>
                <td className={CELL}>
                  <StatusBadge status={incident.verification_status} />
                </td>
                <td className="border-t border-line px-4 py-2.5">
                  <Link
                    href={`/videos/${videoId}?incident=${incident.id}`}
                    className={`${incident.verification_status === "pending" ? PRIMARY_BUTTON : OUTLINE_BUTTON} flex h-11 w-24 items-center justify-center`}
                  >
                    {incident.verification_status === "pending" ? "Review" : "View"}
                  </Link>
                </td>
              </tr>
            ));
          })}
        </tbody>
      </table>
    </div>
  );
}
