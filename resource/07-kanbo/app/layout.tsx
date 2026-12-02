import type { Metadata } from "next";
import { Bricolage_Grotesque, DM_Sans } from "next/font/google";
import "./globals.css";

// Fonts are wired into Tailwind in app/globals.css (@theme → --font-sans / --font-display).
const body = DM_Sans({ subsets: ["latin"], variable: "--font-dm", display: "swap" });
const display = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-brico", display: "swap" });

export const metadata: Metadata = {
  title: "Kanbo — Collaborative project workspace",
  description: "Kanbo is a persistent collaborative workspace for projects, tasks, and team conversations.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="th" className={`${body.variable} ${display.variable}`}>
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
