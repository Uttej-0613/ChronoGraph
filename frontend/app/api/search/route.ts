import { NextRequest, NextResponse } from "next/server";
export const dynamic = "force-dynamic";
export async function GET(request: NextRequest) {
  const q = request.nextUrl.searchParams.get("q")?.trim() ?? "";
  const source = request.nextUrl.searchParams.get("source_type") ?? "";
  if (!q || q.length > 500 || (source && !["slack","github","jira"].includes(source))) {
    return NextResponse.json({error:"Invalid search parameters."},{status:400});
  }
  // Fixed server-side origin: no user-controlled upstream URLs.
  const url = new URL("http://127.0.0.1:8000/api/v1/search");
  url.searchParams.set("q",q);
  if (source) url.searchParams.set("source_type",source);
  try {
    const response = await fetch(url,{cache:"no-store",signal:AbortSignal.timeout(10000),redirect:"error"});
    if (!response.ok) throw new Error("upstream");
    return NextResponse.json(await response.json(),{headers:{"Cache-Control":"no-store"}});
  } catch {
    return NextResponse.json({error:"Evidence API unavailable. Start the FastAPI server on port 8000."},{status:502});
  }
}
