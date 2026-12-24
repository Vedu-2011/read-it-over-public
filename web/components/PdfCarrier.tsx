"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { takeFile } from "@/lib/handoff";

const LOOK_EVERY_MS = 60;
const GIVE_UP_MS = 6000;

/** On /fix: if a PDF was dropped on the home page, hand it to the page's own file picker, as if the visitor had chosen it. */
export function PdfCarrier() {
  const pathname = usePathname();
  useEffect(() => {
    if (!pathname.startsWith("/fix")) return;
    const file = takeFile();
    if (!file) return;
    const t0 = Date.now();
    const timer = setInterval(() => {
      const input = document.querySelector<HTMLInputElement>('main input[type="file"]');
      if (!input && Date.now() - t0 < GIVE_UP_MS) return;
      clearInterval(timer);
      if (!input) return;
      const box = new DataTransfer();
      box.items.add(file);
      input.files = box.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }, LOOK_EVERY_MS);
  }, [pathname]);
  return null;
}
