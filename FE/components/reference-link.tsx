/** Connector observation reference: a clickable link when it is an http(s) URL, plain text otherwise. */
export function isExternalReference(reference: string | null | undefined): reference is string {
  return typeof reference === "string" && /^https:\/\/[^\s]+$/i.test(reference.trim());
}

export function ReferenceLink({ reference, className }: { reference: string; className?: string }) {
  if (!isExternalReference(reference)) return <>{reference}</>;
  return <a className={["underline underline-offset-2 hover:text-foreground", className].filter(Boolean).join(" ")} href={reference.trim()} rel="noopener noreferrer" target="_blank">{reference}</a>;
}
