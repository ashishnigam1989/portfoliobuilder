"use client";

import Link from "next/link";
import { createContext, useContext, useMemo, useState } from "react";

import { staffHeaders, staffReady } from "@/lib/admin-console";
import { problemMessage, studioClient } from "@/lib/browser-api";

type StaffContextValue = {
  ticket: string;
  reason: string;
  ready: boolean;
  generation: number;
  headers: (version?: number) => Record<string, string>;
  requireStepUp: () => void;
};

const StaffContext = createContext<StaffContextValue | null>(null);

export function useAdminStaff(): StaffContextValue {
  const value = useContext(StaffContext);
  if (!value) {
    throw new Error("Admin screens must render inside the admin shell.");
  }
  return value;
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const [ticket, setTicket] = useState("");
  const [reason, setReason] = useState("ABUSE_MODERATION");
  const [stepUp, setStepUp] = useState(false);
  const [password, setPassword] = useState("");
  const [stepMessage, setStepMessage] = useState<string | null>(null);
  const [generation, setGeneration] = useState(0);

  const ready = staffReady(ticket, reason);
  const value = useMemo<StaffContextValue>(
    () => ({
      ticket,
      reason,
      ready,
      generation,
      headers: (version?: number) => staffHeaders(ticket, reason, version),
      requireStepUp: () => setStepUp(true),
    }),
    [ticket, reason, ready, generation],
  );

  async function confirmStepUp(event: React.FormEvent) {
    event.preventDefault();
    const result = await studioClient().POST("/api/v1/auth/step-up/verify", {
      body: { method: "PASSWORD", password },
    });
    if (!result.response.ok) {
      setStepMessage(problemMessage(result.error));
      return;
    }
    setPassword("");
    setStepUp(false);
    setStepMessage("Step-up confirmed. The staff request can run again.");
    setGeneration((current) => current + 1);
  }

  return (
    <StaffContext.Provider value={value}>
      <a href="#main">Skip to content</a>
      <header>
        <p>Platform staff</p>
        <nav aria-label="Admin">
          <ul>
            <li>
              <Link href="/admin/moderation">Moderation</Link>
            </li>
            <li>
              <Link href="/admin/reserved-handles">Reserved handles</Link>
            </li>
            <li>
              <Link href="/admin/templates">Templates</Link>
            </li>
            <li>
              <Link href="/support/workspaces/lookup">Support diagnostics</Link>
            </li>
          </ul>
        </nav>
      </header>
      <form
        aria-label="Staff justification"
        onSubmit={(event) => {
          event.preventDefault();
          setGeneration((current) => current + 1);
        }}
      >
        <label>
          Ticket id
          <input
            name="ticket"
            value={ticket}
            minLength={3}
            maxLength={120}
            onChange={(event) => setTicket(event.target.value)}
            required
          />
        </label>
        <label>
          Reason code
          <input
            name="reason"
            value={reason}
            minLength={3}
            maxLength={64}
            onChange={(event) => setReason(event.target.value)}
            required
          />
        </label>
        <button type="submit">Use this justification</button>
        <p>{ready ? "Staff requests include this ticket and reason." : "Enter a ticket and a reason before loading staff data."}</p>
      </form>
      {stepUp ? (
        <form aria-label="Step-up" onSubmit={confirmStepUp}>
          <p>Confirm your password before this staff request.</p>
          <label>
            Password
            <input
              name="password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>
          <button type="submit">Confirm step-up</button>
        </form>
      ) : null}
      {stepMessage ? <p role="status">{stepMessage}</p> : null}
      {children}
    </StaffContext.Provider>
  );
}
