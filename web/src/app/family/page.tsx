"use client";

import { FamilySettings } from "@/components/FamilySettings";
import { FamilyTimeline } from "@/components/FamilyTimeline";
import { Problem, Shell } from "@/components/Shell";
import { SignIn } from "@/components/SignIn";
import type { FamilyPage } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useApi } from "@/lib/use-link";

export default function Page() {
  const [token, setToken] = useSession();
  const { data, error, status, reload } = useApi<FamilyPage>("/family", token || null, 3000);
  const signedOut = token === "" || status === 401;
  return (
    <Shell wide>
      {signedOut ? (
        <SignIn onDone={setToken} />
      ) : (
        <>
          {error && <Problem>{error}</Problem>}
          {data && token && (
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
                <FamilyTimeline page={data} token={token} onChange={() => void reload()} />
              </div>
              <FamilySettings page={data} token={token} onChange={() => void reload()} onSignOut={() => setToken("")} />
            </div>
          )}
        </>
      )}
    </Shell>
  );
}
