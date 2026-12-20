import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { createPublicFetch, stripCredentialHeaders } from "../../../src/frontend/src/lib/api-client/public-client";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

describe("public fetch", () => {
  it("strips cookie and authorization and omits credentials", async () => {
    const seen: { headers?: Headers; credentials?: RequestCredentials } = {};
    const fakeFetch: typeof fetch = async (_input, init) => {
      seen.headers = new Headers(init?.headers);
      seen.credentials = init?.credentials;
      return new Response("ok");
    };
    const publicFetch = createPublicFetch(fakeFetch);
    await publicFetch("https://api.example/health/live", {
      headers: {
        Cookie: "session=secret",
        Authorization: "Bearer secret",
        "X-Request-ID": "trace-1",
      },
      credentials: "include",
    });
    expect(seen.headers?.get("cookie")).toBeNull();
    expect(seen.headers?.get("authorization")).toBeNull();
    expect(seen.headers?.get("x-request-id")).toBe("trace-1");
    expect(seen.credentials).toBe("omit");
    const stripped = stripCredentialHeaders(new Headers({ cookie: "a=b", authorization: "c" }));
    expect(stripped.get("cookie")).toBeNull();
    expect(stripped.get("authorization")).toBeNull();
  });
});

describe("frontend boundary", () => {
  it("passes the dependency denylist", () => {
    execFileSync("node", ["scripts/check-frontend-denylist.mjs"], { cwd: repoRoot, stdio: "pipe" });
  });

  it("does not persist a CSRF token in localStorage", () => {
    const source = readFileSync(
      path.join(repoRoot, "src/frontend/src/lib/api-client/client.ts"),
      "utf8",
    );
    expect(source.includes("localStorage")).toBe(false);
  });
});
