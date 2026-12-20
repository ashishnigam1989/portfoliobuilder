import Link from "next/link";

export default function MarketingHome() {
  return (
    <main>
      <h1>Portfolio Builder</h1>
      <p>
        Engineering foundation shell. Career profiles, portfolios, and resumes are
        later milestones. This page does not call a database or an AI provider.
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
            <Link href="/pricing">Pricing</Link>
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
