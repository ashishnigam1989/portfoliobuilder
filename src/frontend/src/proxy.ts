import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import { classifyHost } from "./lib/host-class";

/**
 * Classify the viewer host before App Router renders.
 * Public hosts rewrite to the snapshot renderer. The renderer calls the public resolver.
 * Cookie and Authorization are removed on that rewrite.
 */
export function proxy(request: NextRequest) {
  const platformDomain = process.env.NEXT_PUBLIC_PLATFORM_DOMAIN;
  const classification = classifyHost({
    host: request.headers.get("host") ?? "",
    pathname: request.nextUrl.pathname,
    platformDomain,
  });

  if (classification.reservedInfrastructure) {
    return new NextResponse("Not found", {
      status: 404,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });
  }

  if (classification.hostClass === "APP") {
    if (classification.redirectToAppHost && platformDomain) {
      const target = request.nextUrl.clone();
      target.hostname = `app.${platformDomain}`;
      target.protocol = "https:";
      target.port = "";
      return NextResponse.redirect(target, 308);
    }
    return NextResponse.next();
  }

  const url = request.nextUrl.clone();
  url.pathname = `/_sites/${classification.siteKey ?? "unpublished"}`;
  const headers = new Headers(request.headers);
  headers.delete("cookie");
  headers.delete("authorization");
  return NextResponse.rewrite(url, { request: { headers } });
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
