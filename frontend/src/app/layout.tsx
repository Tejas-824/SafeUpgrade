// Root layout: fonts, page metadata, and the shared header, footer and scroll helper around every page.
// Header and BackToTop read the current URL, so Next.js 16 requires them to sit inside <Suspense>.
import type { Metadata } from "next";
import { Bricolage_Grotesque, DM_Sans, JetBrains_Mono } from "next/font/google";
import { Suspense } from "react";
import BackToTop from "@/components/BackToTop";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import "./globals.css";

const display = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-bricolage", display: "swap" });
const sans = DM_Sans({ subsets: ["latin"], variable: "--font-dm-sans", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-jetbrains", display: "swap" });

export const metadata: Metadata = {
  title: "SafeUpgrade: know what breaks before you upgrade",
  description:
    "Upload a package.json or requirements.txt and get a cited report of the breaking changes that affect you.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${sans.variable} ${mono.variable}`}>
      <body className="flex min-h-screen flex-col font-sans">
        <Suspense fallback={<div className="h-[57px] border-b-2 border-ink bg-cream" />}>
          <Header />
        </Suspense>
        <div className="flex-1">{children}</div>
        <Footer />
        <Suspense fallback={null}>
          <BackToTop />
        </Suspense>
      </body>
    </html>
  );
}