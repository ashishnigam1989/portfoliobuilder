import { AdminShell } from "@/components/admin-shell";
import { SessionGate } from "@/components/session-gate";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionGate>
      <AdminShell>{children}</AdminShell>
    </SessionGate>
  );
}
