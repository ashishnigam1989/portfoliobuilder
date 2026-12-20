import { createPublicClient } from "@/lib/api-client/client";

export const dynamic = "force-dynamic";

type PlanCard = {
  plan_code: string;
  display_name: string;
  entitlements: { capability_key: string; limit_type: string }[];
};

export default async function PricingPage() {
  const base = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
  let plans: PlanCard[] = [];
  let unavailable = false;
  try {
    const result = await createPublicClient(base).GET("/api/v1/billing/plans", {
      params: { query: { plan_scope: "B2C_WORKSPACE" } },
    });
    if (result.data && isPlanList(result.data)) {
      plans = result.data.items.filter((item) => item.plan_scope === "B2C_WORKSPACE" || !item.plan_scope);
    } else {
      unavailable = true;
    }
  } catch {
    unavailable = true;
  }

  return (
    <main>
      <h1>Pricing</h1>
      <p>Plan names and limits come from the API.</p>
      {unavailable ? <p role="status">Plans are unavailable right now.</p> : null}
      <ul>
        {plans.map((plan) => (
          <li key={plan.plan_code}>
            <h2>{plan.display_name}</h2>
            <p>{plan.plan_code}</p>
            <ul>
              {plan.entitlements.map((entitlement) => (
                <li key={entitlement.capability_key}>
                  {entitlement.capability_key}: {entitlement.limit_type}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </main>
  );
}

function isPlanList(value: unknown): value is { items: (PlanCard & { plan_scope?: string })[] } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
