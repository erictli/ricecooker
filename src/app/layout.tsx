import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

const inter = localFont({
  src: "../fonts/InterVariable.woff2",
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Ricecooker, LLC",
  description:
    "Ricecooker is a product lab and consultancy run by Eric Li. We design and build well-crafted software for ourselves and others.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="font-ui antialiased">{children}</body>
    </html>
  );
}
