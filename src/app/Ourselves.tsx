"use client";

import Image from "next/image";
import { useEffect, useId, useRef, useState } from "react";

export type Product = {
  name: string;
  /** What it is, in a few words. */
  line: string;
  /** Where it lives; without one it is listed but not linked. */
  href?: string;
  status?: string;
  /** Its app icon, square, from public/ (design/app-icons.py makes them). */
  icon?: string;
};

// "ourselves" in the statement, as a button that opens a small card of what we make for ourselves, under the
// paragraph (which it is placed against), each linked once it has somewhere to go; one without anywhere yet is
// shown faded. A click anywhere else or Escape closes it. The card stays in the page while hidden, so the names
// are in its text all the same.
export default function Ourselves({ products, className = "" }: { products: Product[]; className?: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const card = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      const t = e.target as Node;
      if (!button.current?.contains(t) && !card.current?.contains(t)) setOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", key);
    };
  }, [open]);

  return (
    <>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
        className={`cursor-pointer ${className}`}
      >
        ourselves
      </button>
      <span
        ref={card}
        id={id}
        className={`absolute top-full left-0 z-20 mt-2.5 block w-max max-w-[calc(100vw-3rem)] rounded-[11px] bg-white/85 p-1.5 text-[13px] leading-[1.35] shadow-[0_10px_30px_-10px_rgb(0_0_0/0.18)] ring-1 ring-black/[0.06] backdrop-blur-md transition duration-200 ease-out motion-reduce:transition-none ${
          open ? "visible translate-y-0 opacity-100" : "invisible -translate-y-1 opacity-0"
        }`}
      >
        {products.map((p) => {
          // one with nowhere to go yet is faded
          const soon = !p.href;
          const body = (
            <>
              {p.icon && (
                <Image
                  src={p.icon}
                  alt=""
                  width={36}
                  height={36}
                  unoptimized // already small
                  className={`size-9 shrink-0 rounded-[22.5%] ring-1 ring-black/10 ${soon ? "opacity-45" : ""}`}
                />
              )}
              <span className="block">
                <span className={`block ${soon ? "text-neutral-950/45" : "text-neutral-950"}`}>
                  {p.name}
                  {p.status && ` (${p.status})`}
                </span>
                <span className={`block ${soon ? "text-neutral-950/35" : "text-neutral-950/55"}`}>{p.line}</span>
              </span>
            </>
          );
          const row = "flex items-center gap-3 rounded-md py-1.5 pr-3 pl-1.5";
          return p.href ? (
            <a
              key={p.name}
              href={p.href}
              target="_blank"
              rel="noopener"
              className={`${row} transition-colors hover:bg-black/[0.04]`}
            >
              {body}
            </a>
          ) : (
            <span key={p.name} aria-disabled className={row}>
              {body}
            </span>
          );
        })}
      </span>
    </>
  );
}
