import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const SOURCES = new Set(["slack", "github", "jira"]);
const ENTITY_ID = /^entity:[0-9a-f]{64}$/;

type InvestigationInput = {
  question?: unknown;
  entity_id?: unknown;
  start_at?: unknown;
  end_at?: unknown;
  source_type?: unknown;
  limit?: unknown;
  max_depth?: unknown;
};

function validDate(value: unknown): value is string {
  return typeof value === "string" && value.length <= 40 && !Number.isNaN(Date.parse(value))
    && /(?:Z|[+-]\d{2}:\d{2})$/i.test(value);
}

export async function POST(request: NextRequest) {
  let body: InvestigationInput;
  try {
    const parsed: unknown = await request.json();
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return NextResponse.json({ error: "Request body must be a JSON object." }, { status: 400 });
    }
    body = parsed as InvestigationInput;
  } catch {
    return NextResponse.json({ error: "Request body must be valid JSON." }, { status: 400 });
  }

  const question = typeof body.question === "string" ? body.question.trim() : "";
  if (!question || question.length > 500) {
    return NextResponse.json({ error: "Question must contain 1–500 characters." }, { status: 400 });
  }
  if (body.entity_id !== undefined && body.entity_id !== null
      && (typeof body.entity_id !== "string" || !ENTITY_ID.test(body.entity_id))) {
    return NextResponse.json({ error: "Entity ID must use entity:<64 lowercase hex> format." }, { status: 400 });
  }
  if (body.source_type !== undefined && body.source_type !== null
      && (typeof body.source_type !== "string" || !SOURCES.has(body.source_type))) {
    return NextResponse.json({ error: "Unsupported source filter." }, { status: 400 });
  }
  if (body.start_at !== undefined && body.start_at !== null && !validDate(body.start_at)) {
    return NextResponse.json({ error: "Start date must be an ISO timestamp with timezone." }, { status: 400 });
  }
  if (body.end_at !== undefined && body.end_at !== null && !validDate(body.end_at)) {
    return NextResponse.json({ error: "End date must be an ISO timestamp with timezone." }, { status: 400 });
  }
  if (validDate(body.start_at) && validDate(body.end_at)
      && Date.parse(body.start_at) >= Date.parse(body.end_at)) {
    return NextResponse.json({ error: "Start date must be earlier than end date." }, { status: 400 });
  }
  const limit = body.limit ?? 25;
  const maxDepth = body.max_depth ?? 3;
  if (typeof limit !== "number" || !Number.isInteger(limit) || limit < 1 || limit > 100
      || typeof maxDepth !== "number" || !Number.isInteger(maxDepth) || maxDepth < 1 || maxDepth > 5) {
    return NextResponse.json({ error: "Limit must be 1–100 and max depth must be 1–5." }, { status: 400 });
  }

  const payload = {
    question,
    ...(body.entity_id ? { entity_id: body.entity_id } : {}),
    ...(body.start_at ? { start_at: body.start_at } : {}),
    ...(body.end_at ? { end_at: body.end_at } : {}),
    ...(body.source_type ? { source_type: body.source_type } : {}),
    limit,
    max_depth: maxDepth,
  };

  // The upstream origin is fixed; clients cannot make this route fetch arbitrary URLs.
  try {
    const response = await fetch("http://127.0.0.1:8000/api/v1/investigations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
      signal: AbortSignal.timeout(20000),
      redirect: "error",
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      const status = response.status >= 400 && response.status < 500 ? response.status : 502;
      return NextResponse.json(
        { error: typeof data?.detail === "string" ? data.detail : "Investigation request failed." },
        { status },
      );
    }
    return NextResponse.json(data, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json(
      { error: "Investigation API unavailable. Start the FastAPI server on port 8000." },
      { status: 502 },
    );
  }
}
