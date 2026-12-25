import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "ChronoGraph | Enterprise Forensics",
  description: "Evidence-first temporal enterprise forensics research prototype and project review.",
};
export default function Layout({ children }: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>;
}
