"use client";
import dynamic from "next/dynamic";
// The project lives in this browser, so there is nothing to draw on a server.
const App = dynamic(() => import("../components/App"), { ssr: false });
export default function Page() { return <App />; }
