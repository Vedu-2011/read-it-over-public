import type { Metadata } from "next";
import { Player } from "@/components/player/Player";

export const metadata: Metadata = {
  title: "Drop a worksheet",
  description: "Drop a worksheet PDF and hear it read the way it is written, then download the fixed PDF. Runs in your browser.",
};

export default function FixPage() {
  return (
    <main id="main">
      <Player />
    </main>
  );
}
