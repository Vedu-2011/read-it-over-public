import { Player } from "@/components/player/Player";
import { SITE_URL } from "@/lib/links";
import { pageMeta } from "@/lib/share";

export const metadata = pageMeta(SITE_URL, "/fix/", {
  title: "Fix a worksheet",
  description: "Add a worksheet PDF and hear it read the way it is written, then download the fixed PDF. Runs in your browser.",
});

export default function FixPage() {
  return (
    <main id="main">
      <Player />
    </main>
  );
}
