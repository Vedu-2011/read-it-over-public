import type { Metadata, Viewport } from "next";
import { Lexend, Schibsted_Grotesk } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const schibsted = Schibsted_Grotesk({ variable: "--font-schibsted", subsets: ["latin"], weight: ["700", "800", "900"] });
const lexend = Lexend({ variable: "--font-lexend", subsets: ["latin"], weight: ["400", "500"] });

export const metadata: Metadata = {
  title: { default: "Read It Over", template: "%s · Read It Over" },
  description: "Makes a math worksheet say “four over four” to a student who can't see it.",
};

export const viewport: Viewport = { themeColor: "#f5f2ec" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${schibsted.variable} ${lexend.variable}`}>
      <body>
        <a className="skip-link" href="#main">
          Skip to main content
        </a>
        <header className="sticky top-3 z-40 flex justify-center px-3 pt-3">
          <nav
            aria-label="Main"
            className="flex items-center gap-0.5 rounded-[12px] bg-[color-mix(in_oklab,var(--paper)_80%,white)]/90 p-1.5 shadow-[0_0_0_1px_rgb(0_0_0/0.07),0_14px_40px_-22px_rgb(21_23_28/0.45)] backdrop-blur"
          >
            <Link
              href="/"
              className="font-display whitespace-nowrap rounded-[8px] bg-[var(--cobalt)] px-2.5 py-2 text-[0.95rem] font-extrabold text-white sm:text-[1.05rem]"
            >
              Read It Over
            </Link>
            <Link href="/fix/" className="whitespace-nowrap rounded-[8px] px-2 py-2 text-[0.9rem] font-medium hover:bg-[var(--paper-2)] sm:px-3 sm:text-[1rem]">
              Fix a worksheet
            </Link>
            <Link href="/how/" className="whitespace-nowrap rounded-[8px] px-2 py-2 text-[0.9rem] font-medium hover:bg-[var(--paper-2)] sm:px-3 sm:text-[1rem]">
              How it works
            </Link>
          </nav>
        </header>
        {children}
        <footer className="mx-auto max-w-6xl px-5 pb-12 pt-20 text-[0.95rem] text-[var(--ink-2)] sm:px-8">
          <p>
            Made by Vedhanth for ForgeHacks, December 2026. Your PDF is read inside your own browser.{" "}
            <Link className="link" href="/how/#limits">
              What it can’t do yet
            </Link>
          </p>
        </footer>
      </body>
    </html>
  );
}
