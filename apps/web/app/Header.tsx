import { useState } from "react";
import type { Incident } from "./api";
import UploadDialog from "./UploadDialog";

export default function Header({ incidents }: { incidents: Incident[] | null }) {
  const [uploading, setUploading] = useState(false);
  const pending = incidents?.filter((incident) => incident.verification_status === "pending").length;

  return (
    <header className="flex h-16 items-center gap-5 bg-navy px-6 text-white">
      <p className="mr-auto text-[22px] font-bold">FAI System</p>
      {pending !== undefined && (
        <p className="text-[#d3e0ec]">
          {pending} {pending === 1 ? "incident" : "incidents"} to review
        </p>
      )}
      <button
        type="button"
        onClick={() => setUploading(true)}
        className="h-11 rounded-md bg-white px-5 font-semibold text-navy hover:bg-page"
      >
        Upload video
      </button>
      {uploading && <UploadDialog onClose={() => setUploading(false)} />}
    </header>
  );
}
