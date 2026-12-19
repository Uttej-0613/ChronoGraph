import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "ChronoGraph | Evidence Explorer", description: "Explore historical enterprise evidence" };
export default function Layout({ children }: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>;
}
