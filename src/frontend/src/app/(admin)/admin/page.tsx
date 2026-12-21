import Link from "next/link";

export default function AdminHomePage() {
  return (
    <main id="main">
      <h1>Admin</h1>
      <p>Manual moderation, reserved handles, template status, and read-only support diagnostics.</p>
      <ul>
        <li>
          <Link href="/admin/moderation">Moderation queue</Link>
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
    </main>
  );
}
