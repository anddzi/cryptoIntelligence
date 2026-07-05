import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/Providers";
import { Nav } from "@/components/Nav";
import { TokenGate } from "@/components/TokenGate";

export const metadata: Metadata = {
  title: "Crypto Intelligence Terminal",
  description: "Read-only crypto decision-support terminal",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <Nav />
          <main className="mx-auto max-w-7xl px-4 py-6">
            <TokenGate>{children}</TokenGate>
          </main>
        </Providers>
      </body>
    </html>
  );
}
