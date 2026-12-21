"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function StudioChrome({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname.endsWith("/preview")) {
    return children;
  }
  const match = pathname.match(/^\/workspaces\/([^/]+)/);
  const workspaceId = match?.[1];

  return (
    <>
      <a href="#main">Skip to content</a>
      <header>
        <p>Portfolio Builder</p>
        <nav aria-label="Studio">
          <ul>
            {workspaceId ? (
              <>
                <li>
                  <Link href={`/workspaces/${workspaceId}/dashboard`}>Dashboard</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/profile`}>Profile</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/portfolios`}>Portfolios</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/resumes`}>Resumes</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/media`}>Media</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/ai`}>Suggestions</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/settings`}>Settings</Link>
                </li>
                <li>
                  <Link href={`/workspaces/${workspaceId}/audit`}>Audit</Link>
                </li>
              </>
            ) : (
              <li>
                <Link href="/workspaces">Workspaces</Link>
              </li>
            )}
            <li>
              <Link href="/account">Account</Link>
            </li>
          </ul>
        </nav>
      </header>
      {children}
    </>
  );
}
