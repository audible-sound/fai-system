import type { Video } from "./api";

const STEPS = [
  { stage: "uploaded", text: "Uploaded" },
  { stage: "preparing", text: "Preparing video" },
  { stage: "tracking", text: "Tracking vehicles" },
  { stage: "checking", text: "Checking for an accident" },
  { stage: "assessing", text: "Assessing the accident" },
  { stage: "done", text: "Report ready" },
];

const STYLES = {
  done: { text: "", circle: "fill-success stroke-success", icon: "stroke-white", path: "m8 12.5 2.5 2.5L16 9.5" },
  current: { text: "font-bold text-primary", circle: "stroke-primary", icon: "stroke-primary", path: "M12 7v5l3 2" },
  failed: { text: "font-bold text-danger", circle: "stroke-danger", icon: "stroke-danger", path: "m9 9 6 6m0-6-6 6" },
  waiting: { text: "text-[#5b6976]", circle: "stroke-outline", icon: "", path: "" },
};

function stepState(video: Video, index: number): keyof typeof STYLES {
  if (video.status === "completed") return "done";
  // An older video has no stage, so only the upload is known
  const current = STEPS.findIndex((step) => step.stage === video.stage);
  if (index === 0 || index < current) return "done";
  if (index > current) return "waiting";
  return video.status === "failed" ? "failed" : "current";
}

export default function Progress({ video }: { video: Video }) {
  return (
    <section className="rounded-lg border border-line bg-white p-5">
      <h2 className="text-lg font-bold">Progress</h2>
      <ol className="mt-3 space-y-2">
        {STEPS.map((step, index) => {
          const state = stepState(video, index);
          const style = STYLES[state];
          return (
            <li key={step.stage} data-state={state} className={`flex items-center gap-2.5 ${style.text}`}>
              <svg viewBox="0 0 24 24" className="size-5.5" fill="none" strokeWidth="2" aria-hidden="true">
                <circle cx="12" cy="12" r="9.5" className={style.circle} />
                <path d={style.path} className={style.icon} strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              {step.text}
              {state === "failed" && <span className="sr-only">, failed</span>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
