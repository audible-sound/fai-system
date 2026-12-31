"use client";

import { useEffect, useState } from "react";
import { errorText, getIncidents, type Incident } from "./api";
import Header from "./Header";
import IncidentTable from "./IncidentTable";
import { STATUS } from "./labels";

type Filter = "all" | Incident["verification_status"];

const FILTERS: Filter[] = ["all", "pending", "confirmed", "modified", "rejected"];

export default function Dashboard() {
  const [incidents, setIncidents] = useState<Incident[] | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Filter>("all");

  useEffect(() => {
    getIncidents()
      .then((found) => {
        setIncidents(found);
        setError("");
      })
      .catch((error) => setError(errorText(error, "The incidents could not be loaded. Try again.")));
  }, []);

  const matching = (name: Filter) =>
    (incidents ?? []).filter((incident) => name === "all" || incident.verification_status === name);

  return (
    <>
      <Header incidents={incidents} />
      <main className="p-6">
        {error && (
          <p role="alert" className="mb-4 font-medium text-danger">
            {error}
          </p>
        )}
        <h1 className="text-[28px] leading-8 font-bold">Incidents</h1>
        {incidents && incidents.length === 0 && (
          <p className="mt-4 rounded-lg border border-line bg-white p-6 font-medium">
            No incidents yet. Upload a video to check it for accidents.
          </p>
        )}
        {incidents && incidents.length > 0 && (
          <>
            <div className="my-4 flex gap-2">
              {FILTERS.map((name) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={filter === name}
                  onClick={() => setFilter(name)}
                  className={`h-11 rounded-md border px-4 font-semibold ${
                    filter === name ? "border-primary bg-primary text-white" : "border-outline bg-white hover:bg-page"
                  }`}
                >
                  {name === "all" ? "All" : STATUS[name].text} {matching(name).length}
                </button>
              ))}
            </div>
            <IncidentTable all={incidents} shown={matching(filter)} />
          </>
        )}
      </main>
    </>
  );
}
