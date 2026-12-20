import { NextResponse } from "next/server";
export const dynamic = "force-dynamic";
export async function GET() {
  try {
    const response = await fetch("http://127.0.0.1:8000/health", {
      cache: "no-store", signal: AbortSignal.timeout(2000), redirect: "error",
    });
    if (!response.ok) throw new Error("backend unavailable");
    return NextResponse.json({ status: "ok", mode: "synthetic-demo" });
  } catch {
    return NextResponse.json({ status: "unavailable" }, { status: 503 });
  }
}
