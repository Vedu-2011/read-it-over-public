import type { Metadata, Viewport } from "next";
import { Lexend } from "next/font/google";
import Link from "next/link";
import { INTRO_WAIT_SCRIPT, Motion } from "@/components/Motion";
import { PdfCarrier } from "@/components/PdfCarrier";
import { SILENT_WHEN_ROBOT } from "@/lib/silent-voice";
import "./globals.css";

// One geometric face, used huge for display and plain for reading (Lexend was drawn for reading ease).
const lexend = Lexend({ variable: "--font-lexend", subsets: ["latin"], weight: ["300", "400", "500", "600", "700"] });

export const metadata: Metadata = {
  title: { default: "Read It Over · Math you can hear", template: "%s · Read It Over" },
  description: "Makes a math worksheet PDF say “four fourths” to a student who uses a screen reader. Runs in your browser.",
};

export const viewport: Viewport = { themeColor: "#faf6ef" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={lexend.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SILENT_WHEN_ROBOT }} />
        <script dangerouslySetInnerHTML={{ __html: INTRO_WAIT_SCRIPT }} />
      </head>
      <body>
        <a className="skip-link" href="#main">
          Skip to main content
        </a>
        <header className="site-head">
          <Link href="/" className="wordmark">
            <span>Read</span> <span aria-hidden="true" className="wordmark-dot" /> <span>It Over</span>
          </Link>
          <nav aria-label="Main" className="capsule">
            <Link href="/how/" className="capsule-link">
              How it works
            </Link>
            <Link href="/" className="capsule-chip">
              <span className="sr-only">Home</span>
              <span aria-hidden="true" className="chip-frac">
                <span>4</span>
                <span className="chip-bar" />
                <span>4</span>
              </span>
            </Link>
            <Link href="/fix/" className="capsule-link">
              Fix a worksheet
            </Link>
          </nav>
        </header>
        <Motion />
        <PdfCarrier />
        {children}
        <footer className="site-foot">
          <p>
            Made by Vedhanth for ForgeHacks, December 2026. Your PDF is read inside your own browser and never uploaded.{" "}
            <a className="link" href="/how/#limits">
              What it can’t do yet
            </a>
          </p>
        </footer>
      </body>
    </html>
  );
}
