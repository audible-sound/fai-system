import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { errorText, getCameras, uploadVideo, type Camera } from "./api";
import { OUTLINE_BUTTON, PRIMARY_BUTTON } from "./labels";

const FAILED = "The video could not be uploaded. Try again.";

export default function UploadDialog({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [cameraId, setCameraId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
    loadCameras().catch((error) => setError(errorText(error, FAILED)));
  }, []);

  async function loadCameras() {
    const found = await getCameras();
    setCameras(found);
    setCameraId((current) => current || found[0].id);
    return found;
  }

  function chooseFile(chosen: File | null) {
    const isMp4 = chosen?.name.toLowerCase().endsWith(".mp4");
    setFile(isMp4 ? chosen : null);
    setError(chosen && !isMp4 ? "This file is not an mp4. Choose another video." : "");
  }

  async function upload(event: React.FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      // The list is empty if the API was off when the pop-up opened
      const camera = cameraId || (await loadCameras())[0].id;
      const video = await uploadVideo(file, camera);
      onClose();
      router.push(`/videos/${video.id}`);
    } catch (error) {
      setError(errorText(error, FAILED));
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby="upload-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      className="mx-auto mt-27.5 w-120 rounded-lg p-6 text-ink backdrop:bg-player/60"
    >
      <form onSubmit={upload}>
        <h2 id="upload-title" className="text-[22px] font-bold">
          Upload video
        </h2>
        <label className="mt-4 block text-[15px] font-semibold">
          Camera
          <select
            value={cameraId}
            onChange={(event) => setCameraId(event.target.value)}
            disabled={busy}
            className="mt-1.5 block h-11 w-full rounded-md border border-field bg-white px-2.5 text-base font-normal"
          >
            {cameras.map((camera) => (
              <option key={camera.id} value={camera.id}>
                {camera.id}, {camera.location}
              </option>
            ))}
          </select>
        </label>
        <label className="mt-4 block text-[15px] font-semibold">
          Video (.mp4)
          <input
            type="file"
            accept=".mp4,video/mp4"
            onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
            disabled={busy}
            className="mt-1.5 block h-11 w-full rounded-md border border-field p-1.25 text-base font-normal text-muted file:mr-3 file:h-8 file:rounded file:bg-button file:px-3 file:font-medium file:text-ink"
          />
        </label>
        {error && (
          <p role="alert" className="mt-3 font-medium text-danger">
            {error}
          </p>
        )}
        <div className="mt-4.5 flex justify-end gap-2.5">
          <button type="button" onClick={onClose} disabled={busy} className={`${OUTLINE_BUTTON} h-11 px-5`}>
            Cancel
          </button>
          <button type="submit" disabled={!file || busy} className={`${PRIMARY_BUTTON} h-11 px-6`}>
            {busy ? "Uploading..." : "Upload"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
