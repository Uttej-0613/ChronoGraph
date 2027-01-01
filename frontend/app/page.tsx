"use client";
import { useRef, useState } from "react";
import type { FormEvent } from "react";
import InvestigationPanel from "./components/InvestigationPanel";

type Evidence = { id:string; source_type:string; source_uri:string; author:string; title:string; content:string; occurred_at:string };
type Turn = { query:string; source:string; items:Evidence[]; error?:string };
const examples = ["AWS GCP migration", "rollback concerns", "pilot approval"];
export default function Home() {
  const [query,setQuery] = useState("");
  const [source,setSource] = useState("");
  const [turns,setTurns] = useState<Turn[]>([]);
  const [busy,setBusy] = useState(false);
  const lock = useRef(false);
  async function search(value:string) {
    const q = value.trim();
    if (!q || q.length > 500 || lock.current) return;
    lock.current = true; setBusy(true); setQuery("");
    const params = new URLSearchParams({q});
    if(source) params.set("source_type",source);
    let turn:Turn = {query:q,source,items:[]};
    try {
      const response = await fetch("/api/search?"+params.toString(),{cache:"no-store",signal:AbortSignal.timeout(15000)});
      const data = await response.json();
      if(!response.ok) throw new Error(data.error || "Search failed.");
      if(!Array.isArray(data.items)) throw new Error("Invalid evidence response.");
      turn.items = data.items;
    } catch(error) { turn.error = error instanceof Error ? error.message : "Search failed."; }
    finally { setTurns(previous=>[...previous,turn]); lock.current=false; setBusy(false); }
  }
  function submit(event:FormEvent<HTMLFormElement>) { event.preventDefault(); void search(query); }
  return <main className="mx-auto max-w-5xl px-5 py-8 md:py-14">
    <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-6">
      <div><p className="text-xs tracking-widest text-cyan-300 uppercase">Enterprise forensics / research prototype</p><h1 className="mt-2 text-3xl font-semibold">ChronoGraph</h1></div>
      <span className="rounded-full border border-slate-700 px-3 py-1 text-xs text-slate-300">Synthetic data · Week 1</span>
    </header>
    <section className="py-8"><h2 className="text-xl font-medium">Evidence explorer</h2><p className="mt-2 text-sm leading-6 text-slate-400">Search historical Slack, GitHub and Jira records. Results are lexical matches, not AI-generated answers or verified graph relationships.</p>
      <div className="mt-4 flex flex-wrap gap-2">{examples.map(example=><button key={example} disabled={busy} onClick={()=>void search(example)} className="rounded-lg border border-slate-700 px-3 py-2 text-sm hover:bg-slate-800 disabled:opacity-50">{example}</button>)}</div>
    </section>
    <section aria-label="Search conversation" aria-live="polite" className="space-y-6">
      {turns.map((turn,index)=><article key={index} className="space-y-3"><div className="ml-auto max-w-xl rounded-xl bg-slate-800 p-4"><p className="text-xs text-slate-400">You · {turn.source || "All sources"}</p><p className="mt-1 break-words">{turn.query}</p></div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 md:p-6"><h3 className="font-medium text-cyan-300">Evidence results</h3>
        {turn.error ? <p role="alert" className="mt-3 text-rose-300">{turn.error}</p> : <><p className="mt-2 text-sm text-slate-400">{turn.items.length ? turn.items.length+" matching records, ordered chronologically." : "No matching evidence. Try different keywords; absence of evidence is not proof."}</p>
        <div className="mt-4 space-y-3">{turn.items.map(item=><div key={item.id} className="rounded-lg border border-slate-700 p-4"><p className="text-xs uppercase tracking-wide text-cyan-300">{item.source_type} · {new Date(item.occurred_at).toLocaleString("en-GB",{timeZone:"UTC"})} UTC</p><h4 className="mt-2 font-semibold">{item.title}</h4><p className="text-sm text-slate-400">{item.author}</p><p className="mt-3 whitespace-pre-wrap break-words text-sm leading-6">{item.content}</p><p className="mt-3 break-all text-xs text-slate-400">Source: {item.source_uri}</p></div>)}</div></>}
        </div></article>)}
      {busy && <p role="status" className="text-sm text-slate-400">Searching evidence…</p>}
    </section>
    <form onSubmit={submit} className="mt-8 space-y-3 rounded-xl border border-slate-700 bg-slate-900 p-4">
      <label htmlFor="source" className="block text-sm text-slate-300">Source filter</label><select id="source" value={source} onChange={e=>setSource(e.target.value)} className="rounded border border-slate-700 bg-slate-950 p-2 text-sm"><option value="">All sources</option><option value="slack">Slack</option><option value="github">GitHub</option><option value="jira">Jira</option></select>
      <label htmlFor="query" className="block text-sm text-slate-300">Search historical evidence</label><div className="flex flex-wrap gap-2"><input id="query" value={query} onChange={e=>setQuery(e.target.value)} maxLength={500} placeholder="e.g. GCP pilot" className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 p-3"/><button disabled={busy || !query.trim()} className="rounded-lg bg-cyan-300 px-5 py-3 font-semibold text-slate-950 disabled:opacity-40">Search</button></div>
    </form>
    <InvestigationPanel />
    <footer className="mt-8 text-xs text-slate-500">ChronoGraph · Local development only · Graph reasoning and live enterprise data are not enabled.</footer>
  </main>;
}
