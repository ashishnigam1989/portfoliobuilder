import { notFound } from "next/navigation";

export default async function UnpublishedSite({
  params,
}: {
  params: Promise<{ siteKey: string }>;
}) {
  await params;
  notFound();
}
