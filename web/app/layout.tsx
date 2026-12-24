import type { Metadata, Viewport } from "next";
import { Lexend } from "next/font/google";
import Link from "next/link";
import { Mark } from "@/components/Icon";
import { Voices } from "@/components/Voices";
import { PdfCarrier } from "@/components/PdfCarrier";
import { REPO_URL } from "@/lib/links";
import { KEEP_EARLY_PRESSES } from "@/lib/early";
import { SILENT_WHEN_ROBOT } from "@/lib/silent-voice";
import { WAKE_VOICE } from "@/lib/wake-voice";
import "./globals.css";

// One geometric face, used large and plain (Lexend was drawn for reading ease). The variable file: one download, every weight.
const lexend = Lexend({ variable: "--font-lexend", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "Read It Over · Math you can hear", template: "%s · Read It Over" },
  description: "Finds the math in a worksheet PDF and writes it into the file as words, like “four fourths”. Runs in your browser.",
};

export const viewport: Viewport = { themeColor: "#fbf6ee" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={lexend.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SILENT_WHEN_ROBOT }} />
        <script dangerouslySetInnerHTML={{ __html: WAKE_VOICE }} />
        <script dangerouslySetInnerHTML={{ __html: KEEP_EARLY_PRESSES }} />
      </head>
      <body>
        <a className="skip-link" href="#main">
          Skip to main content
        </a>
        <header className="site-head">
          <nav aria-label="Main" className="wrap">
            <Link href="/" className="wordmark">
              <Mark />
              <span>Read It Over<span className="sr-only">, home</span></span>
            </Link>
            <Link href="/how/" className="to-how">How it works</Link>
            <Link href="/fix/">Fix a worksheet</Link>
          </nav>
        </header>
        <Voices />
        <PdfCarrier />
        {children}
        <footer className="site-foot wrap">
          <p>Made by Vedhanth.</p>
          <ul role="list">
            <li><Link href="/how/">How it works</Link></li>
            <li><Link href="/how/#limits">What it can’t do</Link></li>
            <li><Link href="/how/#extension">Chrome extension</Link></li>
            {REPO_URL && <li><a href={REPO_URL}>Code</a></li>}
          </ul>
        </footer>
      </body>
    </html>
  );
}
