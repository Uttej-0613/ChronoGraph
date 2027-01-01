"use client";

import { useRef, useState } from "react";
import type { FormEvent } from "react";

type Evidence = {
  evidence_id: string;
  source_record_id: string;
  source_uri: string;
  quote: string;
  verification: string;
};
type Investigation = {
  query_type: string;
  explanation: string;
  evidence: Evidence[];
  result: { count?: number };
  coverage_gaps: string[];
  truncated_possible: boolean;
};
type Turn = { question: string; data?: Investigation; error?: string };

function safeSourceUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.toString() : null;
  } catch {
    return null;
  }
}

export default function InvestigationPanel() {
  const [question, setQuestion] = useState("");
  const [entityId, setEntityId] = useState("");
  const [source, setSource] = useState("");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);

  async function investigate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const q = question.trim();
    if (!q || lock.current) return;
    lock.current = true;
    setBusy(true);
    const turn: Turn = { question: q };
    const payload = {
      question: q,
      ...(entityId.trim() ? { entity_id: entityId.trim() } : {}),
      ...(source ? { source_type: source } : {}),
      ...(startAt ? { start_at: new Date(startAt).toISOString() } : {}),
      ...(endAt ? { end_at: new Date(endAt).toISOString() } : {}),
      limit: 25,
      max_depth: 3,
    };
    try {
      const response = await fetch("/api/investigations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        cache: "no-store",
        signal: AbortSignal.timeout(25000),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Investigation failed.");
      if (!Array.isArray(data.evidence) || !Array.isArray(data.coverage_gaps)) {
        throw new Error("The investigation API returned an invalid response.");
      }
      turn.data = data as Investigation;
    } catch (error) {
      turn.error = error instanceof Error ? error.message : "Investigation failed.";
    } finally {
      setTurns(previous => [turn, ...previous]);
      lock.current = false;
      setBusy(false);
    }
  }

  return <section id="investigation" className="mt-10 border-t border-slate-800 pt-8">
    <div>
      <p className="text-xs uppercase tracking-widest text-cyan-300">Temporal reasoning · Day 18</p>
      <h2 className="mt-2 text-2xl font-semibold">Investigation workspace</h2>
      <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">
        Route a question through the investigation API. The workspace displays source-linked evidence and coverage gaps; it does not invent a narrative conclusion.
      </p>
    </div>

    <form onSubmit={investigate} className="mt-5 grid gap-4 rounded-xl border border-slate-700 bg-slate-900 p-4 md:grid-cols-2">
      <div className="md:col-span-2">
        <label htmlFor="investigation-question" className="mb-2 block text-sm text-slate-300">Investigation question</label>
        <textarea id="investigation-question" required maxLength={500} value={question}
          onChange={event => setQuestion(event.target.value)}
          placeholder="e.g. What evidence mentions the GCP migration and rollback concerns?"
          className="min-h-24 w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm outline-none focus:border-cyan-400"/>
      </div>
      <div>
        <label htmlFor="investigation-source" className="mb-2 block text-sm text-slate-300">Source filter</label>
        <select id="investigation-source" value={source} onChange={event => setSource(event.target.value)}
          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm">
          <option value="">All sources</option><option value="slack">Slack</option><option value="github">GitHub</option><option value="jira">Jira</option>
        </select>
      </div>
      <div>
        <label htmlFor="investigation-entity" className="mb-2 block text-sm text-slate-300">Entity ID (required for path investigations)</label>
        <input id="investigation-entity" value={entityId} onChange={event => setEntityId(event.target.value)}
          placeholder="entity: followed by 64 lowercase hex characters"
          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm"/>
      </div>
      <div>
        <label htmlFor="investigation-start" className="mb-2 block text-sm text-slate-300">Start (optional, local time)</label>
        <input id="investigation-start" type="datetime-local" value={startAt} onChange={event => setStartAt(event.target.value)}
          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm"/>
      </div>
      <div>
        <label htmlFor="investigation-end" className="mb-2 block text-sm text-slate-300">End (optional, local time)</label>
        <input id="investigation-end" type="datetime-local" value={endAt} onChange={event => setEndAt(event.target.value)}
          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm"/>
      </div>
      <div className="md:col-span-2 flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-slate-500">Bounded to 25 results and a maximum path depth of 3.</p>
        <button disabled={busy || !question.trim()} className="rounded-lg bg-cyan-300 px-5 py-3 text-sm font-semibold text-slate-950 disabled:opacity-40">
          {busy ? "Investigating…" : "Run investigation"}
        </button>
      </div>
    </form>

    <div aria-live="polite" className="mt-6 space-y-4">
      {turns.map((turn, index) => <article key={index} className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 md:p-6">
        <p className="text-xs text-slate-500">INVESTIGATION QUESTION</p>
        <p className="mt-1 font-medium">{turn.question}</p>
        {turn.error ? <p role="alert" className="mt-4 text-sm text-rose-300">{turn.error}</p> : turn.data && <>
          <div className="mt-4 flex flex-wrap gap-2 text-xs">
            <span className="rounded-full bg-cyan-400/10 px-3 py-1 text-cyan-200">{turn.data.query_type.replaceAll("_", " ")}</span>
            <span className="rounded-full bg-slate-700 px-3 py-1 text-slate-300">{turn.data.result?.count ?? turn.data.evidence.length} result(s)</span>
            {turn.data.truncated_possible && <span className="rounded-full bg-amber-400/10 px-3 py-1 text-amber-200">Possible truncation</span>}
          </div>
          <p className="mt-3 text-sm leading-6 text-slate-400">{turn.data.explanation}</p>
          <h3 className="mt-5 font-semibold text-cyan-200">Source-linked evidence ({turn.data.evidence.length})</h3>
          {turn.data.evidence.length ? <div className="mt-3 space-y-3">{turn.data.evidence.map(item =>
            <div key={item.evidence_id} className="rounded-lg border border-slate-700 p-4">
              <p className="text-xs text-slate-500">{item.source_record_id} · {item.verification}</p>
              <blockquote className="mt-2 whitespace-pre-wrap break-words border-l-2 border-cyan-400 pl-3 text-sm leading-6 text-slate-200">{item.quote}</blockquote>
              {safeSourceUrl(item.source_uri) ? <a href={safeSourceUrl(item.source_uri) ?? undefined} target="_blank" rel="noopener noreferrer" className="mt-3 inline-block break-all text-xs text-cyan-300 underline">Open source record</a> : <p className="mt-3 break-all text-xs text-slate-500">Source URI: {item.source_uri}</p>}
            </div>
          )}</div> : <p className="mt-2 text-sm text-slate-400">No evidence was returned. Absence of evidence is not proof.</p>}
          {turn.data.coverage_gaps.length > 0 && <div className="mt-5 rounded-lg border border-amber-500/30 bg-amber-500/5 p-4">
            <h4 className="text-sm font-semibold text-amber-200">Coverage gaps</h4>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-300">{turn.data.coverage_gaps.map((gap, gapIndex) => <li key={gapIndex}>{gap}</li>)}</ul>
          </div>}
          <p className="mt-4 text-xs text-slate-500">Claims returned: 0. Evidence is shown for human interpretation; no AI-generated conclusion is asserted.</p>
        </>}
      </article>)}
      {busy && <p role="status" className="text-sm text-slate-400">Running bounded investigation…</p>}
    </div>
  </section>;
}
