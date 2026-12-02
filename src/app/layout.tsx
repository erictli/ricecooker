import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Ricecooker, LLC",
  description: "Ricecooker, LLC makes Collar, a lifting app for iPhone.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
