export function ShellPlaceholder({
  title,
  group,
  note,
}: {
  title: string;
  group: string;
  note: string;
}) {
  return (
    <main>
      <h1>{title}</h1>
      <p>{note}</p>
      <p>
        Route group <code>{group}</code>. This is the Phase 8 shell. Product screens
        arrive in a later milestone.
      </p>
    </main>
  );
}
