"use client";

import { useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

const REASONS = [
  "PHISHING",
  "MALWARE",
  "IMPERSONATION",
  "ILLEGAL_CONTENT",
  "SPAM",
  "OTHER",
] as const;

export default function AbuseReportPage() {
  const [reportedUrl, setReportedUrl] = useState("");
  const [reason, setReason] = useState<(typeof REASONS)[number]>("PHISHING");
  const [notes, setNotes] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    const result = await studioClient().POST("/api/v1/public/abuse-reports", {
      body: {
        reported_url: reportedUrl,
        reason_category: reason,
        reporter_notes: notes.trim() ? notes.trim() : null,
      },
    });
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage("Report received. A person reviews it. This form does not take the page offline.");
    setReportedUrl("");
    setNotes("");
  }

  return (
    <main id="main">
      <h1>Report abuse</h1>
      <p>Tell us about a public page that looks like phishing, malware, impersonation, or other abuse.</p>
      <form onSubmit={submit}>
        <label>
          Public URL
          <input
            name="reported_url"
            type="url"
            value={reportedUrl}
            onChange={(event) => setReportedUrl(event.target.value)}
            required
          />
        </label>
        <label>
          Reason
          <select name="reason" value={reason} onChange={(event) => setReason(event.target.value as (typeof REASONS)[number])}>
            {REASONS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label>
          Notes
          <textarea name="notes" value={notes} maxLength={1000} onChange={(event) => setNotes(event.target.value)} />
        </label>
        <button type="submit">Submit report</button>
      </form>
      {error ? <p role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
    </main>
  );
}
