"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

export default function SupportLookupPage() {
  const router = useRouter();
  const [workspaceId, setWorkspaceId] = useState("");

  return (
    <main id="main">
      <h1>Support diagnostics</h1>
      <p>This view is read only. It does not edit profile, portfolio, or resume content.</p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          router.push(`/support/workspaces/${workspaceId.trim()}`);
        }}
      >
        <label>
          Workspace id
          <input
            name="workspaceId"
            value={workspaceId}
            onChange={(event) => setWorkspaceId(event.target.value)}
            required
          />
        </label>
        <button type="submit">Open diagnostics</button>
      </form>
    </main>
  );
}
