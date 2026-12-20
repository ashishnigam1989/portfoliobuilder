import { ShellPlaceholder } from "@/components/shell-placeholder";

export default function LoginPlaceholder() {
  return (
    <ShellPlaceholder
      title="Sign in"
      group="(auth)"
      note="Account screens stay empty until the tenancy milestone. No password is collected here."
    />
  );
}
