import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { GuideProviders } from "@/components/GuideProviders";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "VitalMind | Healthcare AI & Dynamic Pricing Platform",
  description:
    "Unified healthcare screening with XAI & conformal deferral (not a medical device) paired with constrained RL dynamic pricing and diagnostic lab slot balancing.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${plusJakarta.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-white font-sans text-[#111315]">
        <GuideProviders>{children}</GuideProviders>
      </body>
    </html>
  );
}
