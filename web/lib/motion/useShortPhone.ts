"use client";
import { useEffect, useState } from "react";

const TOO_SHORT_PX = 740;

/** True on an upright screen too short for a whole scene. It measures the screen with the browser's bars showing (100svh),
 *  so a phone whose bars slide away while scrolling does not change layout under the reader's thumb. */
export function useShortPhone(): boolean {
  const [short, setShort] = useState(false);
  useEffect(() => {
    const measure = () => {
      const probe = document.createElement("div");
      probe.style.cssText = "position:absolute;visibility:hidden;width:0;height:100svh";
      document.body.append(probe);
      const h = probe.offsetHeight;
      probe.remove();
      setShort(innerWidth <= h && h <= TOO_SHORT_PX);
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);
  return short;
}
