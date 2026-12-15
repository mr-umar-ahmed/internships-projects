import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "VitalSense & PriceMind | Next-Gen ML Platform",
  description:
    "Unified healthcare risk/XAI assistant (not a medical device) and RL dynamic pricing platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
