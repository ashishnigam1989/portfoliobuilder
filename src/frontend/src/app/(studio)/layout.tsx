import { SessionGate } from "@/components/session-gate";
import { StudioChrome } from "@/components/studio-chrome";

export default function StudioLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionGate>
      <StudioChrome>{children}</StudioChrome>
    </SessionGate>
  );
}
