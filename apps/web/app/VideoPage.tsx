"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { errorText, getIncidents, getVideo, type Draft, type Incident, type Video } from "./api";
import Decision from "./Decision";
import Header from "./Header";
import { formatDate, StatusBadge } from "./labels";
import Progress from "./Progress";
import Report from "./Report";

const CHECK_MS = 2000;
const CARD = "rounded-lg border border-line bg-white p-6";

const newDraft = (incident: Incident): Draft => ({
  priority: incident.priority,
  agencies: incident.agencies,
  note: incident.note ?? "",
});

export default function VideoPage({ id }: { id: number }) {
  const incidentParam = Number(useSearchParams().get("incident"));
  const [video, setVideo] = useState<Video | null>(null);
  const [allIncidents, setAllIncidents] = useState<Incident[] | null>(null);
  const [error, setError] = useState("");
  // Changes that are not saved yet, by incident ID, so they stay when another tab is opened
  const [drafts, setDrafts] = useState<Record<number, Draft | undefined>>({});

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;

    async function load() {
      let finished = false;
      try {
        const video = await getVideo(id);
        const incidents = await getIncidents();
        if (stopped) return;
        setVideo(video);
        setAllIncidents(incidents);
        setError("");
        finished = video.status === "completed" || video.status === "failed";
      } catch (error) {
        if (stopped) return;
        setError(errorText(error, "Video not found."));
        finished = !(error instanceof TypeError); // keep trying while the API is off
      }
      if (!finished) timer = setTimeout(load, CHECK_MS);
    }

    load();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id]);

  const incidents = (allIncidents ?? []).filter((incident) => incident.video_id === id).sort((a, b) => a.id - b.id);
  const incident = incidents.find((item) => item.id === incidentParam) ?? incidents[0];
  const finished = video?.status === "completed" || video?.status === "failed";

  const openIncident = (incidentId: number) => window.history.replaceState(null, "", `?incident=${incidentId}`);
  const setDraft = (incidentId: number, draft?: Draft) =>
    setDrafts((current) => ({ ...current, [incidentId]: draft }));

  function saveIncident(saved: Incident) {
    setAllIncidents((current) => current && current.map((item) => (item.id === saved.id ? saved : item)));
    setDraft(saved.id);
  }

  function renderResult() {
    if (!finished) return <Processing />;
    if (video?.status === "failed") {
      return (
        <p className={`${CARD} font-medium text-danger`}>
          This video could not be processed. Check that it plays, then upload it again.
        </p>
      );
    }
    if (!incident) {
      return <p className={`${CARD} font-medium`}>No accident found. There is nothing to review in this video.</p>;
    }
    return (
      <Report
        key={incident.id}
        incident={incident}
        draft={draft}
        onChange={(changed) => setDraft(incident.id, changed)}
      />
    );
  }

  // A decided incident is locked until "Change decision" gives it a draft
  const draft =
    incident && (drafts[incident.id] ?? (incident.verification_status === "pending" ? newDraft(incident) : undefined));

  return (
    <>
      <Header incidents={allIncidents} />
      <main className="p-6">
        {error && (
          <p role="alert" className="mb-4 font-medium text-danger">
            {error}
          </p>
        )}
        <Link href="/" className="inline-flex items-center gap-2 font-semibold text-primary hover:underline">
          <svg viewBox="0 0 24 24" className="size-4.5" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden="true">
            <path d="m15 5-7 7 7 7" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          All incidents
        </Link>
        <h1 className="mt-2.5 text-[28px] leading-8 font-bold">Video {id}</h1>
        {video && (
          <>
            <p className="mt-1.5 text-muted">
              {video.camera_id}
              {video.location && `, ${video.location}`}
              {!finished && ". Processing now"}
              {finished && incident && `. Processed ${formatDate(incident.timestamp)}`}
            </p>
            <div className="mt-3 grid grid-cols-[minmax(0,1fr)_300px] items-start gap-5">
              <div>
                {finished && incidents.length > 1 && (
                  <div className="mb-3 flex flex-wrap gap-2">
                    {incidents.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={item === incident}
                        onClick={() => openIncident(item.id)}
                        className={`flex h-12 items-center gap-3 rounded-md border-2 bg-white px-4 font-semibold ${
                          item === incident ? "border-primary" : "border-line hover:border-outline"
                        }`}
                      >
                        Incident {item.id} <StatusBadge status={item.verification_status} />
                      </button>
                    ))}
                  </div>
                )}
                {finished && video.moving_camera && (
                  <p className="mb-3 font-medium text-warning">
                    The camera seems to be moving, so the results may be wrong.
                  </p>
                )}
                {renderResult()}
              </div>
              <div className="grid gap-4">
                {finished && incident && (
                  <Decision
                    key={incident.id}
                    incident={incident}
                    draft={draft}
                    nextPending={incidents.find(
                      (item) => item !== incident && item.verification_status === "pending",
                    )}
                    onChange={(changed) => setDraft(incident.id, changed)}
                    onEdit={() => setDraft(incident.id, newDraft(incident))}
                    onSaved={saveIncident}
                    onOpen={openIncident}
                  />
                )}
                <Progress video={video} />
              </div>
            </div>
          </>
        )}
      </main>
    </>
  );
}

function Processing() {
  return (
    <section className={CARD}>
      <h2 className="text-[22px] font-bold">Checking the video for accidents</h2>
      <p className="mt-1 text-muted">The report appears here when all steps are finished.</p>
      <div className="mt-5 grid grid-cols-[3fr_2fr] gap-6" aria-hidden="true">
        <div className="aspect-video rounded-md bg-skeleton" />
        <div className="space-y-4.5">
          {[1, 2, 3, 4].map((line) => (
            <div key={line} className="h-4.5 rounded bg-skeleton" />
          ))}
        </div>
        <div className="col-span-2 h-16 rounded-md bg-skeleton" />
      </div>
    </section>
  );
}
