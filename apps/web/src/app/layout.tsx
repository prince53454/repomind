import type { Metadata } from "next";
import type { ReactNode } from "react";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";

import { AppShell } from "@/components/layout/app-shell";
import { CommandPaletteProvider } from "@/components/layout/command-palette-provider";
import { AuthProvider } from "@/components/providers/auth-provider";
import { PreviewSessionProvider } from "@/components/providers/preview-session";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { ToastProvider } from "@/components/ui/toast";
import { TooltipProvider } from "@/components/ui/tooltip";
import { themeInitScript } from "@/lib/theme";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "RepoMind — Developer intelligence",
    template: "%s · RepoMind",
  },
  description:
    "Self-hosted developer intelligence workspace for debugging reports, reviewing verified repairs and exploring code knowledge.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${GeistSans.variable} ${GeistMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="min-h-svh bg-background font-sans text-foreground antialiased">
        <ThemeProvider>
          <TooltipProvider>
            <ToastProvider>
              <PreviewSessionProvider>
                <AuthProvider>
                  <CommandPaletteProvider>
                    <AppShell>{children}</AppShell>
                  </CommandPaletteProvider>
                </AuthProvider>
              </PreviewSessionProvider>
            </ToastProvider>
          </TooltipProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
