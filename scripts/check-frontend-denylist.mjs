#!/usr/bin/env node
/**
 * FE-BOUNDARY-01. package.json and the lockfile must not name these packages.
 */
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const forbidden = new Set([
  "pg",
  "postgres",
  "redis",
  "ioredis",
  "openai",
  "@anthropic-ai/sdk",
  "stripe",
  "razorpay",
]);

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../src/frontend",
);

function declaredDependencies(manifest) {
  return [
    ...Object.keys(manifest.dependencies ?? {}),
    ...Object.keys(manifest.devDependencies ?? {}),
    ...Object.keys(manifest.optionalDependencies ?? {}),
  ];
}

function lockfilePackages(lock) {
  const names = [];
  for (const key of Object.keys(lock.packages ?? {})) {
    if (!key.startsWith("node_modules/")) {
      continue;
    }
    const parts = key.split("node_modules/");
    names.push(parts[parts.length - 1]);
  }
  return names;
}

const manifest = JSON.parse(readFileSync(path.join(frontendRoot, "package.json"), "utf8"));
const lock = JSON.parse(readFileSync(path.join(frontendRoot, "package-lock.json"), "utf8"));
const found = [...declaredDependencies(manifest), ...lockfilePackages(lock)].filter((name) =>
  forbidden.has(name),
);

if (found.length > 0) {
  console.error(`Frontend denylist violation: ${[...new Set(found)].join(", ")}`);
  process.exit(1);
}
