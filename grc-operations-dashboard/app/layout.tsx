import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GapZer0 GRC 운영 대시보드",
  description: "GapZer0 Framework 기반 GRC 및 워크스페이스 운영 현황",
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko">
      <body className="antialiased">{children}</body>
    </html>
  );
}
