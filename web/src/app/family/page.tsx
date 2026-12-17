"use client";

import { FamilySettings } from "@/components/FamilySettings";
import { FamilyTimeline } from "@/components/FamilyTimeline";
import { Problem, Shell } from "@/components/Shell";
import type { FamilyPage } from "@/lib/api";
import { useApi, useKey } from "@/lib/use-link";

export default function Page() {
  const key = useKey();
  const { data, error, reload } = useApi<FamilyPage>("/family", key, 3000);
  return (
    <Shell wide>
      {error && <Problem>{error}</Problem>}
      {data && key && (
        <div className="grid items-start gap-12 pt-4 lg:grid-cols-[1fr_22rem]">
          <div className="space-y-6">
            <div>
              <h1 className="font-sign text-4xl">{data.timeline.family.guardian.name}'s family</h1>
              {data.timeline.alerts.every((alert) => alert.state === "acknowledged") && (
                <p className="mt-1 text-lg text-quiet">
                  {data.timeline.calls.length === 0
                    ? "Open the listening screen on a spare phone, then play a sample call there to see an alert."
                    : "All quiet. We'll message you if that changes."}
                </p>
              )}
            </div>
            <FamilyTimeline page={data} token={key} onChange={() => void reload()} />
          </div>
          <FamilySettings page={data} token={key} onChange={() => void reload()} />
        </div>
      )}
    </Shell>
  );
}
