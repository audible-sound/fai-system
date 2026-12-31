import { useRef, useState } from "react";
import { clipUrl, type Incident } from "./api";

const BOX_SECONDS = 0.5; // the vehicles move, so the box is only shown this close to the crash

export default function ClipPlayer({ incident }: { incident: Incident }) {
  const video = useRef<HTMLVideoElement>(null);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  const [duration, setDuration] = useState(0);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [missing, setMissing] = useState(false);

  if (missing) {
    return (
      <p className="flex aspect-video items-center rounded-md bg-skeleton p-6 font-medium">
        Clip not found. Watch the original video before you decide.
      </p>
    );
  }

  const { incident: crash, clip_start: clipStart } = incident.module_outputs;
  const nearCrash = clipStart !== undefined && Math.abs(time - (crash.timestamp - clipStart)) <= BOX_SECONDS;
  const [x1, y1, x2, y2] = crash.accident_box;

  function togglePlay() {
    if (playing) video.current?.pause();
    else video.current?.play().catch(() => {}); // stops early if another incident is opened
  }

  function seek(seconds: number) {
    if (video.current) video.current.currentTime = seconds;
    setTime(seconds);
  }

  return (
    <div className="overflow-hidden rounded-md bg-player text-white">
      <div className="relative overflow-hidden">
        <video
          ref={video}
          src={clipUrl(incident.id)}
          muted
          playsInline
          onClick={togglePlay}
          onLoadedMetadata={(event) => {
            const { videoWidth, videoHeight, duration } = event.currentTarget;
            setSize({ width: videoWidth, height: videoHeight });
            setDuration(duration);
          }}
          onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onError={() => setMissing(true)}
          className={`w-full ${size ? "" : "aspect-video"}`}
        />
        {size && nearCrash && (
          <div
            className="pointer-events-none absolute border-3 border-crash"
            style={{
              left: `${(x1 / size.width) * 100}%`,
              top: `${(y1 / size.height) * 100}%`,
              width: `${((x2 - x1) / size.width) * 100}%`,
              height: `${((y2 - y1) / size.height) * 100}%`,
            }}
          >
            <span
              className={`absolute -left-0.75 bg-crash px-2 text-sm font-bold text-ink ${y1 / size.height < 0.1 ? "top-0" : "bottom-full"}`}
            >
              Crash
            </span>
          </div>
        )}
      </div>

      <div className="flex h-14 items-center gap-5 px-4">
        <button type="button" onClick={togglePlay} aria-label={playing ? "Pause" : "Play"} className="p-1.5">
          <svg viewBox="0 0 24 24" className="size-5" fill="currentColor" aria-hidden="true">
            <path d={playing ? "M5 4h5v16H5zM14 4h5v16h-5z" : "M6 3l15 9-15 9z"} />
          </svg>
        </button>
        <input
          type="range"
          aria-label="Position in the clip"
          min={0}
          max={duration}
          step={0.1}
          value={time}
          onChange={(event) => seek(Number(event.target.value))}
          className="min-w-0 flex-1 accent-crash"
        />
        <span className="tabular-nums">
          {time.toFixed(1)} / {Math.round(duration)} s
        </span>
      </div>
    </div>
  );
}
