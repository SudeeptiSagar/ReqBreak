import localFont from "next/font/local";
import "./globals.css";

const archivo = localFont({ src: "./archivo.woff2", weight: "100 900", variable: "--archivo", display: "swap", declarations: [{ prop: "font-stretch", value: "62% 125%" }] });
export const metadata = { title: "ReqBreak", description: "Change one requirement and see what breaks, by how much, and where it is written.",
  icons: { icon: process.env.NODE_ENV === "development" ? "/icon.png" : "/static/icon.png" } };
export const viewport = { themeColor: "#10182B", viewportFit: "cover" };

export default function Layout({ children }) {
  return <html lang="en" className={archivo.variable}><body>{children}<noscript>ReqBreak needs JavaScript.</noscript></body></html>;
}
