import Link from "next/link";

export default function MarketingHome() {
  return (
    <main>
      <h1>Portfolio Builder</h1>
      <p>
        Build a draft portfolio from the facts already in your profile. Publishing a
        public site is a later step. This page does not call a database.
      </p>
      <nav aria-label="Foundation shells">
        <ul>
          <li>
            <Link href="/login">Sign in</Link>
          </li>
          <li>
            <Link href="/register">Create an account</Link>
          </li>
          <li>
            <Link href="/templates">Templates</Link>
          </li>
          <li>
            <Link href="/pricing">Pricing</Link>
          </li>
          <li>
            <Link href="/abuse">Report abuse</Link>
          </li>
          <li>
            <Link href="/workspaces">Workspaces</Link>
          </li>
          <li>
            <Link href="/organizations">Organizations</Link>
          </li>
          <li>
            <Link href="/admin">Admin</Link>
          </li>
        </ul>
      </nav>
    </main>
  );
}
