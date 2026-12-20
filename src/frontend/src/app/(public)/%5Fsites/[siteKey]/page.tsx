export default async function UnpublishedSite({
  params,
}: {
  params: Promise<{ siteKey: string }>;
}) {
  await params;
  return (
    <main>
      <h1>Portfolio unpublished</h1>
      <p>
        This host has no published snapshot. Publishing starts in a later milestone.
        This page does not call workspace APIs.
      </p>
    </main>
  );
}
