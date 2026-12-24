import type { Metadata } from "next";
import { Be_Vietnam_Pro, JetBrains_Mono } from "next/font/google";
import { Toaster } from "sonner";
import "./globals.css";

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-vn-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-vn-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "ThưKý — Trợ lý giấy tờ an toàn cho văn phòng Việt",
  description:
    "Che PII tiếng Việt cục bộ, trích xuất cấu trúc có source_quote và đối soát chứng từ.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi" className={`${beVietnamPro.variable} ${jetbrainsMono.variable}`}>
      <body className="font-sans antialiased overflow-hidden bg-app text-ink">
        {children}
        <Toaster
          position="top-center"
          offset={56}
          closeButton
          toastOptions={{
            style: {
              background: "var(--bg-surface)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-hairline)",
              fontFamily: "var(--font-vn-sans), system-ui, sans-serif",
              fontSize: "13px",
            },
          }}
        />
      </body>
    </html>
  );
}
