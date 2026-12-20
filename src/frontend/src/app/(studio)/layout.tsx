import { SessionGate } from "@/components/session-gate";

export default function StudioLayout({ children }: { children: React.ReactNode }) {
  return <SessionGate>{children}</SessionGate>;
}
