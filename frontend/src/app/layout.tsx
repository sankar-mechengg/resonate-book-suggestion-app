import type { Metadata, Viewport } from "next";
import { Instrument_Sans, Libre_Caslon_Display, Newsreader } from "next/font/google";
import "./globals.css";

const caslon = Libre_Caslon_Display({
  weight: "400",
  subsets: ["latin", "latin-ext"],
  variable: "--font-caslon",
});
const newsreader = Newsreader({
  subsets: ["latin", "latin-ext"],
  style: ["normal", "italic"],
  variable: "--font-newsreader",
});
const instrument = Instrument_Sans({
  subsets: ["latin", "latin-ext"],
  variable: "--font-instrument",
});

export const metadata: Metadata = {
  title: { default: "Resonate", template: "%s | Resonate" },
  description:
    "Tell Resonate what is going on in your life. It finds five books whose main character is living through the same thing.",
};

export const viewport: Viewport = {
  themeColor: "#561f3b",
};

// Runs before the first paint, so the chosen theme never flashes.
const themeScript = `(function(){try{var t=localStorage.getItem("theme")}catch(e){}
if(t!=="light"&&t!=="dark")t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";
document.documentElement.dataset.theme=t})()`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${caslon.variable} ${newsreader.variable} ${instrument.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="flex min-h-dvh flex-col antialiased">{children}</body>
    </html>
  );
}
