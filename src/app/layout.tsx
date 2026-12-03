import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { DESCRIPTION, NAME, SITE } from "./site";

const inter = localFont({
  src: "../fonts/InterVariable.woff2",
  variable: "--font-inter",
  display: "swap",
});

// The share image and the icons are files beside this one (opengraph-image.jpg, icon.svg, apple-icon.png,
// favicon.ico), which Next adds to the page's head itself.
export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title: NAME,
  description: DESCRIPTION,
  alternates: { canonical: "/" },
  openGraph: { type: "website", url: "/", siteName: NAME, title: NAME, description: DESCRIPTION, locale: "en_US" },
  twitter: { card: "summary_large_image" },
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
