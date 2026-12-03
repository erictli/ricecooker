"use client";

import { useEffect, useState } from "react";

// The email address, as a link. On a computer a click copies it, and the link says so for a moment: a mail link
// there opens whichever mail app is set up, often none or the wrong one. On a phone, or with a modifier key held,
// it opens mail as usual; and it is still a mail link to copy from its menu, or for a screen reader.
export default function Email({ address, className }: { address: string; className?: string }) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const t = setTimeout(() => setCopied(false), 1600);
    return () => clearTimeout(t);
  }, [copied]);

  return (
    <a
      href={`mailto:${address}`}
      className={className}
      onClick={async (e) => {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        if (!navigator.clipboard || !matchMedia("(pointer: fine)").matches) return;
        e.preventDefault();
        try {
          await navigator.clipboard.writeText(address);
          setCopied(true);
        } catch {
          location.href = `mailto:${address}`;
        }
      }}
    >
      <span aria-live="polite">{copied ? "Copied" : address}</span>
    </a>
  );
}
