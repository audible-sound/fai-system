const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Camera = {
  id: string;
  location: string;
};

export type Video = {
  id: number;
  camera_id: string;
  location: string | null;
  status: "queued" | "processing" | "completed" | "failed";
  stage: string | null; // null for videos uploaded before stages were saved
  moving_camera: boolean;
};

export type Priority = "high" | "medium" | "low" | "review"; // review: the AI could not decide

export type AgencyReason = { agency: string; reason: string };
type RoadEvidence = {
  justification?: string;
  geometry_reason?: string;
  passage_evidence?: string;
  evidence?: Record<string, string[] | number | number[]>;
};

export type Incident = {
  id: number;
  video_id: number;
  camera_id: string;
  location: string | null;
  timestamp: string; // when the video was processed, not when the crash happened
  vehicle_count: number | null;
  severity: string | null;
  obstruction: string | null;
  fire: boolean | null; // null when the AI is not sure
  smoke: boolean | null;
  confidence: { alert: number };
  module_outputs: {
    incident: { timestamp: number; accident_box: number[] }; // seconds and pixels in the video
    alert?: { track_id: number | null; class: string | null };
    severity: { uncertain: boolean; reason?: string; confidence?: number | null };
    obstruction?: RoadEvidence;
    fire_smoke?: {
      boxes?: { class: string; timestamp: number }[];
      fire_confidence?: number;
      smoke_confidence?: number;
    };
    // Missing in older incidents
    clip_start?: number;
    incident_profile?: {
      obstruction?: RoadEvidence;
      decision_support: {
        priority_reason: string;
        recommended_agencies?: AgencyReason[];
        conditional_agencies?: AgencyReason[];
      };
      verification: { review_flags: string[] };
    };
  };
  priority: Priority;
  agencies: string[];
  ai_priority: Priority | null; // null in older incidents
  ai_agencies: string[] | null;
  justification: string;
  verification_status: "pending" | "confirmed" | "modified" | "rejected";
  note: string | null;
};

export type Draft = {
  priority: Priority;
  agencies: string[];
  note: string;
};

// fetch throws a TypeError when the API is off
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(API_URL + path, options);
  if (!response.ok) {
    throw new Error(`The API returned ${response.status} for ${path}`);
  }
  return response.json();
}

export function errorText(error: unknown, otherwise: string) {
  return error instanceof TypeError ? "Cannot connect to the server. Start the API, then try again." : otherwise;
}

export const getCameras = () => request<Camera[]>("/cameras");
export const getIncidents = () => request<Incident[]>("/incidents");
export const getVideo = (id: number) => request<Video>(`/videos/${id}`);

export const clipUrl = (incidentId: number) => `${API_URL}/incidents/${incidentId}/clip`;

export function uploadVideo(file: File, cameraId: string) {
  const body = new FormData();
  body.append("file", file);
  body.append("camera_id", cameraId);
  return request<Video>("/videos", { method: "POST", body });
}

export async function reviewIncident(incidentId: number, decision: "confirm" | "modify" | "reject", draft: Draft) {
  const saved = await request<{ incident: Incident }>(`/incidents/${incidentId}/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      decision,
      priority: draft.priority,
      agencies: draft.agencies,
      notes: draft.note.trim() || null,
    }),
  });
  return saved.incident;
}
