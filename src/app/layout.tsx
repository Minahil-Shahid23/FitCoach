import type { Metadata } from "next";
import { Fraunces, Poppins } from "next/font/google";
import "./globals.css";
import AppHeader from "@/components/AppHeader";
import BottomNav from "@/components/BottomNav";
import PageLeaves from "@/components/PageLeaves";

const poppins = Poppins({
  variable: "--font-poppins",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const fraunces = Fraunces({
  variable: "--font-display",
  subsets: ["latin"],
  weight: ["500", "600"],
});

export const metadata: Metadata = {
  title: "FitCoach | AI-Based Real-Time Fitness Trainer",
  description:
    "Live form feedback from your webcam, with joint-level corrections and progress tracking.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${poppins.variable} ${fraunces.variable} antialiased`}>
        <PageLeaves />
        <AppHeader />
        <div className="min-h-[calc(100vh-3.5rem)] w-full pb-28">{children}</div>
        <BottomNav />
      </body>
    </html>
  );
}
