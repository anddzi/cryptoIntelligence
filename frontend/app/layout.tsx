import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/Providers";
import { AppShell } from "@/components/shell/AppShell";
import { TokenGate } from "@/components/TokenGate";

export const metadata: Metadata = {
  title: "Crypto Intelligence Terminal",
  description: "Read-only crypto decision-support terminal",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <body>
        <Providers>
          <TokenGate>
            <AppShell>{children}</AppShell>
          </TokenGate>
        </Providers>
      </body>
    </html>
  );
}
