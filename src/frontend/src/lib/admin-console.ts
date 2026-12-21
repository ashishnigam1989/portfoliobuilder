/** Staff headers for admin and support calls. The session CSRF header is added by the studio client. */

export function staffHeaders(
  ticket: string,
  reason: string,
  version?: number,
): Record<string, string> {
  const headers: Record<string, string> = {
    "X-Admin-Ticket-Id": ticket.trim(),
    "X-Admin-Reason-Code": reason.trim(),
  };
  if (version != null) {
    headers["If-Match"] = `"v${version}"`;
  }
  return headers;
}

export function staffReady(ticket: string, reason: string): boolean {
  return ticket.trim().length >= 3 && reason.trim().length >= 3;
}
