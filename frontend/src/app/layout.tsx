import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SavemyIT — Personal Application Agent",
  description: "Intelligent, user-controlled internship application discovery, preparation, and cryptographic approval assistant.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased min-h-screen">
        {children}
      </body>
    </html>
  );
}
