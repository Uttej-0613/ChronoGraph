"use client";

import { useMemo, useState } from "react";

type Status = "Complete" | "In progress" | "Pending";
type Feature = { title: string; detail: string; status: Status; area: string; evidence: string };

const features: Feature[] = [
  { title: "Canonical evidence model", detail: "Typed source records, stable IDs, UTC event timestamps and validation.", status: "Complete", area: "Ingestion", evidence: "backend/app/schemas.py · backend/app/ingestion.py" },
  { title: "Offline Slack, GitHub and Jira adapters", detail: "Export normalization, deduplication, rejection reporting and chronological ordering.", status: "Complete", area: "Ingestion", evidence: "backend/app/ingestion.py · data/exports/" },
  { title: "Live connector clients", detail: "Read-only Slack, GitHub and Jira clients with pagination and bounded retries; live credentials and workspace access are not verified.", status: "In progress", area: "Integrations", evidence: "backend/app/slack_connector.py · backend/app/enterprise_connectors.py" },
  { title: "Airflow ingestion DAG", detail: "Three independent source tasks and an atomic merged snapshot, currently configured for synthetic exports.", status: "Complete", area: "Orchestration", evidence: "airflow/dags/chronograph_ingestion.py" },
  { title: "Evidence-bound LLM extraction", detail: "Typed candidate schema, exact-quote checks and provenance; live model quality remains unverified.", status: "In progress", area: "AI extraction", evidence: "backend/app/extraction.py" },
  { title: "Evidence explorer", detail: "Next.js search interface with source filters, chronological lexical results and explicit evidence limitations.", status: "Complete", area: "Frontend", evidence: "frontend/app/page.tsx · frontend/app/api/search/route.ts" },
  { title: "Neo4j connection and schema", detail: "Opt-in driver configuration, connectivity diagnostic, constraints and temporal indexes.", status: "Complete", area: "Graph", evidence: "backend/app/graph_connection.py · backend/app/graph_schema.py" },
  { title: "Transactional graph persistence", detail: "Validated batch import, idempotent upserts, provenance checks and rollback on conflicts.", status: "Complete", area: "Graph", evidence: "backend/app/graph_store.py" },
  { title: "Bounded temporal graph retrieval", detail: "Application-owned parameterized Cypher, read-only sessions, UTC bounds and source-linked results.", status: "Complete", area: "Graph", evidence: "backend/app/temporal_queries.py" },
  { title: "Multi-hop investigation paths", detail: "Bounded chronological paths with cycle protection, stable deduplication and source evidence on every edge.", status: "Complete", area: "Reasoning", evidence: "backend/app/investigation_paths.py · backend/tests/test_investigation_paths.py" },
  { title: "Query routing and evidence answer contracts", detail: "Deterministic route selection plus claim-to-evidence validation and explicit coverage gaps.", status: "Complete", area: "Reasoning", evidence: "backend/app/query_router.py · backend/app/answer_contracts.py · backend/tests/test_query_router.py" },
  { title: "Investigation API and workspace", detail: "FastAPI routes lexical, temporal and multi-hop retrieval; the Next.js workspace displays source-linked evidence and coverage gaps.", status: "Complete", area: "API", evidence: "backend/app/investigation_api.py · frontend/app/components/InvestigationPanel.tsx · docs/day18.md" },
  { title: "Human-reviewed entity alias resolution", detail: "Kind-scoped alias proposals, explicit reviewer decisions and conflict-safe approved mappings; durable persistence is now available, while authenticated review remains pending.", status: "In progress", area: "Trust & quality", evidence: "backend/app/entity_resolution.py · backend/app/alias_store.py · backend/tests/test_entity_resolution.py" },
  { title: "Natural-language answer synthesis", detail: "Execute routed retrieval plans and compose narrative answers without unsupported claims.", status: "Pending", area: "Reasoning", evidence: "Retrieval orchestration and LLM synthesis not implemented" },
  { title: "Persistent identity review and graph promotion", detail: "SQLite persists proposals and decisions with an atomic audit event; API-key-protected create/list/decision/audit routes are implemented, while per-user identity, tenant isolation, frontend wiring and safe graph promotion remain pending.", status: "In progress", area: "Trust & quality", evidence: "backend/app/alias_store.py · backend/app/alias_review_api.py · backend/tests/test_alias_review_api.py · docs/day17.md" },
  { title: "Interactive graph and timeline views", detail: "Visual exploration of connected entities, relationship paths and time windows.", status: "Pending", area: "Frontend", evidence: "Current UI is a lexical evidence explorer" },
  { title: "Production access controls and deployment", detail: "Tenant-aware source permissions, authenticated access, operational monitoring and production deployment.", status: "Pending", area: "Operations", evidence: "Research prototype; local-development configuration" },
];

const roadmap = [
  { day: "14", title: "Investigation API orchestration", detail: "Connect deterministic route selection to bounded retrieval services through validated request and response models." },
  { day: "15", title: "Human-reviewed entity aliases", detail: "Add conservative, kind-scoped alias proposals; only explicit approvals resolve identities and conflicts fail closed." },
  { day: "16", title: "Persistent trust workflow", detail: "Durable review history, reviewer authorization, audit events and safe graph-promotion design." },
  { day: "18", title: "Source-linked investigation workspace", detail: "Connect the investigation API to a bounded Next.js proxy and display evidence, verification labels and coverage gaps." },
  { day: "19–20", title: "Evaluation and hardening", detail: "Build a synthetic golden set, measure citation validity and extraction quality, test failure paths and resource limits." },
  { day: "21–22", title: "Release readiness", detail: "Document setup, verify end-to-end flows, review security boundaries and prepare a reproducible demo." },
];

const statusStyles: Record<Status, string> = {
  Complete: "bg-emerald-400/10 text-emerald-300 ring-1 ring-emerald-400/20",
  "In progress": "bg-amber-400/10 text-amber-300 ring-1 ring-amber-400/20",
  Pending: "bg-slate-500/15 text-slate-300 ring-1 ring-slate-500/30",
};

function Icon({ name, className = "" }: { name: string; className?: string }) {
  const paths: Record<string, string> = {
    grid: "M3 3h7v7H3z M14 3h7v7h-7z M14 14h7v7h-7z M3 14h7v7H3z",
    check: "m5 12 4 4L19 6",
    clock: "M12 8v4l3 2 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
    layers: "m12 3 9 5-9 5-9-5 9-5z M3 12l9 5 9-5 M3 16l9 5 9-5",
    route: "M4 7a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M20 23a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M7 4h5a4 4 0 0 1 4 4v7a4 4 0 0 0 4 4",
    moon: "M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13z",
    sun: "M12 3v2m0 14v2M5.6 5.6 7 7m10 10 1.4 1.4M3 12h2m14 0h2M5.6 18.4 7 17m10-10 1.4-1.4M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0z",
    arrow: "M7 17 17 7M7 7h10v10",
    database: "M4 5c0-1.1 3.6-2 8-2s8 .9 8 2-3.6 2-8 2-8-.9-8-2z M4 5v14c0 1.1 3.6 2 8 2s8-.9 8-2V5 M4 12c0 1.1 3.6 2 8 2s8-.9 8-2",
    shield: "M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M9 12l2 2 4-4",
    menu: "M4 6h16M4 12h16M4 18h16",
  };
  return <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name] ?? paths.grid} /></svg>;
}

export default function ReviewDashboard() {
  const [dark, setDark] = useState(true);
  const [active, setActive] = useState("Overview");
  const [filter, setFilter] = useState<"All" | Status>("All");
  const [mobileOpen, setMobileOpen] = useState(false);
  const filtered = useMemo(() => features.filter(item => filter === "All" || item.status === filter), [filter]);
  const complete = features.filter(item => item.status === "Complete").length;
  const progress = Math.round((18 / 22) * 100);
  const shell = dark ? "bg-[#090e18] text-slate-100" : "bg-[#f4f6fa] text-slate-900";
  const panel = dark ? "border-white/[0.08] bg-[#111a29]" : "border-slate-200 bg-white";
  const muted = dark ? "text-slate-400" : "text-slate-500";
  const nav = ["Overview", "Feature audit", "Architecture", "Roadmap"];
  function go(section: string) {
    setActive(section);
    setMobileOpen(false);
    document.getElementById(section.toLowerCase().replaceAll(" ", "-"))?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return <main className={`min-h-screen transition-colors duration-300 ${shell}`}>
    <div className="flex min-h-screen">
      <aside className={`${mobileOpen ? "fixed inset-y-0 left-0 z-40 flex" : "hidden"} w-64 shrink-0 flex-col border-r ${dark ? "border-white/[0.08] bg-[#0d1421]" : "border-slate-200 bg-white"} p-5 lg:sticky lg:top-0 lg:flex lg:h-screen`}>
        <a href="#overview" className="flex items-center gap-3 px-2 py-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-cyan-400 text-slate-950"><Icon name="layers" className="h-5 w-5"/></span>
          <span><span className="block text-sm font-semibold tracking-wide">CHRONOGRAPH</span><span className={`text-[10px] uppercase tracking-[.22em] ${muted}`}>Research workspace</span></span>
        </a>
        <div className={`mb-3 mt-10 px-3 text-[10px] font-semibold uppercase tracking-[.2em] ${muted}`}>Review navigation</div>
        <nav className="space-y-1">{nav.map(item => <button key={item} onClick={() => go(item)} className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition ${active === item ? (dark ? "bg-cyan-300/10 text-cyan-200" : "bg-cyan-50 text-cyan-800") : (dark ? "text-slate-400 hover:bg-white/5 hover:text-white" : "text-slate-600 hover:bg-slate-100")}`}><Icon name={item === "Overview" ? "grid" : item === "Feature audit" ? "check" : item === "Architecture" ? "database" : "route"} className="h-4 w-4"/>{item}</button>)}</nav>
        <div className={`mt-auto rounded-2xl border p-4 ${panel}`}><div className="flex items-center gap-2 text-xs font-medium"><span className="h-2 w-2 rounded-full bg-emerald-400"/>{18} development days logged</div><p className={`mt-2 text-xs leading-5 ${muted}`}>Mid-project checkpoint · 22-day plan</p><div className={`mt-3 h-1.5 overflow-hidden rounded-full ${dark ? "bg-white/10" : "bg-slate-100"}`}><div className="h-full rounded-full bg-cyan-400" style={{ width: progress + "%" }}/></div></div>
      </aside>

      <div className="min-w-0 flex-1">
        <header className={`sticky top-0 z-30 flex h-16 items-center justify-between border-b px-5 backdrop-blur-xl sm:px-8 ${dark ? "border-white/[0.08] bg-[#090e18]/85" : "border-slate-200 bg-white/85"}`}>
          <div className="flex items-center gap-3"><button className="rounded-lg p-2 lg:hidden" onClick={() => setMobileOpen(!mobileOpen)} aria-label="Toggle navigation"><Icon name="menu" className="h-5 w-5"/></button><span className={`text-xs ${muted}`}>PROJECTS <span className="mx-2">/</span> <span className={dark ? "text-slate-200" : "text-slate-800"}>MID-PROJECT REVIEW</span></span></div>
          <div className="flex items-center gap-3"><span className={`hidden text-xs sm:block ${muted}`}>Day 18 checkpoint</span><button onClick={() => setDark(!dark)} className={`rounded-xl border p-2.5 transition ${panel}`} aria-label="Toggle theme"><Icon name={dark ? "sun" : "moon"} className="h-4 w-4"/></button></div>
        </header>

        <div className="mx-auto max-w-7xl space-y-8 px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
          <section id="overview" className="scroll-mt-24">
            <div className="flex flex-wrap items-center gap-2"><span className="rounded-full bg-cyan-400/10 px-3 py-1 text-[10px] font-semibold uppercase tracking-[.18em] text-cyan-300">Engineering review · 01 / 02</span><span className={`text-xs ${muted}`}>First 18 development days</span></div>
            <div className="mt-5 grid gap-7 xl:grid-cols-[1.45fr_.75fr] xl:items-end">
              <div><h1 className="max-w-3xl text-4xl font-semibold tracking-tight sm:text-5xl lg:text-6xl">From scattered evidence to <span className="text-cyan-400">temporal context.</span></h1><p className={`mt-5 max-w-2xl text-sm leading-7 sm:text-base ${muted}`}>ChronoGraph is an evidence-first enterprise forensics research prototype. It normalizes Slack, GitHub and Jira history, extracts reviewable relationship candidates, stores temporal observations in Neo4j and retrieves bounded, source-linked graph events.</p>
                <div className="mt-6 flex flex-wrap gap-3"><a href="https://github.com/Uttej-0613/ChronoGraph/tree/Uttej" target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200">Explore repository <Icon name="arrow" className="h-4 w-4"/></a><a href="/" className={`inline-flex items-center gap-2 rounded-xl border px-4 py-3 text-sm font-medium transition hover:border-cyan-400/50 ${panel}`}>Open evidence explorer <Icon name="arrow" className="h-4 w-4"/></a></div>
              </div>
              <div className={`relative overflow-hidden rounded-3xl border p-6 sm:p-7 ${panel}`}><div className="absolute -right-12 -top-16 h-48 w-48 rounded-full bg-cyan-400/10 blur-3xl"/><div className="relative flex items-center justify-between"><span className={`text-xs font-medium uppercase tracking-[.16em] ${muted}`}>Delivery checkpoint</span><span className="rounded-full bg-emerald-400/10 px-2.5 py-1 text-[10px] font-semibold text-emerald-300">ON TRACK · TIME ELAPSED</span></div><div className="relative mt-5 flex items-end gap-2"><span className="text-6xl font-semibold tracking-tighter">18</span><span className={`pb-2 text-sm ${muted}`}>/ 22 days</span></div><div className={`mt-5 h-2 overflow-hidden rounded-full ${dark ? "bg-white/10" : "bg-slate-100"}`}><div className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-blue-400" style={{ width: progress + "%" }}/></div><div className={`mt-3 flex justify-between text-xs ${muted}`}><span>Midpoint reached</span><span>{progress}% of planned duration</span></div><p className={`mt-5 border-t pt-4 text-xs leading-5 ${dark ? "border-white/10 text-slate-400" : "border-slate-100 text-slate-500"}`}>This is a schedule measure, not a claim that half of all product functionality is complete.</p></div>
            </div>
          </section>

          <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Development days", value: "18 / 22", note: "82% of planned timeline", icon: "clock" },
              { label: "Implemented areas", value: String(complete), note: "Verified in current source tree", icon: "check" },
              { label: "In progress", value: String(features.filter(f => f.status === "In progress").length), note: "Needs live or semantic verification", icon: "layers" },
              { label: "Pending workstreams", value: String(features.filter(f => f.status === "Pending").length), note: "Not present in current implementation", icon: "route" },
            ].map(card => <div key={card.label} className={`rounded-2xl border p-5 transition hover:-translate-y-0.5 ${panel}`}><div className="flex items-center justify-between"><span className={`text-xs ${muted}`}>{card.label}</span><Icon name={card.icon} className="h-4 w-4 text-cyan-400"/></div><div className="mt-4 text-3xl font-semibold tracking-tight">{card.value}</div><p className={`mt-1 text-xs ${muted}`}>{card.note}</p></div>)}
          </section>

          <section className={`rounded-2xl border p-5 sm:p-6 ${panel}`}>
            <div className="flex flex-wrap items-start justify-between gap-4"><div><p className="text-xs font-semibold uppercase tracking-[.18em] text-cyan-400">Delivery health</p><h2 className="mt-2 text-lg font-semibold">What the current code actually proves</h2></div><span className={`text-xs ${muted}`}>Repository audit · branch Uttej</span></div>
            <div className="mt-5 grid gap-5 md:grid-cols-3">
              <div><div className="flex items-center gap-2 text-sm font-medium"><span className="h-2 w-2 rounded-full bg-emerald-400"/>Implemented in code</div><p className={`mt-2 text-xs leading-5 ${muted}`}>Offline normalization, pipeline, evidence UI, graph schema, transactional persistence and bounded temporal retrieval have corresponding source modules and tests.</p></div>
              <div><div className="flex items-center gap-2 text-sm font-medium"><span className="h-2 w-2 rounded-full bg-amber-400"/>Requires verification</div><p className={`mt-2 text-xs leading-5 ${muted}`}>Live external credentials, actual workspace collection, local model extraction quality and a full end-to-end graph run are not proven by source presence alone.</p></div>
              <div><div className="flex items-center gap-2 text-sm font-medium"><span className="h-2 w-2 rounded-full bg-slate-400"/>Not yet built</div><p className={`mt-2 text-xs leading-5 ${muted}`}>Multi-hop reasoning, cited natural-language answers, identity resolution, graph visualization and production access controls remain future work.</p></div>
            </div>
          </section>

          <section id="feature-audit" className="scroll-mt-24">
            <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-semibold uppercase tracking-[.18em] text-cyan-400">01 — Feature audit</p><h2 className="mt-2 text-2xl font-semibold">Implementation, not assumptions.</h2><p className={`mt-2 text-sm ${muted}`}>Each status reflects the source tree and project documentation inspected for this review.</p></div><div className="flex flex-wrap gap-2">{(["All", "Complete", "In progress", "Pending"] as const).map(item=><button key={item} onClick={() => setFilter(item)} className={`rounded-full px-3 py-2 text-xs font-medium transition ${filter === item ? "bg-cyan-300 text-slate-950" : (dark ? "bg-white/5 text-slate-400 hover:bg-white/10" : "bg-slate-100 text-slate-600 hover:bg-slate-200")}`}>{item}</button>)}</div></div>
            <div className="mt-5 grid gap-3 lg:grid-cols-2">{filtered.map((item,index)=><article key={item.title} className={`rounded-2xl border p-5 transition hover:border-cyan-400/30 ${panel}`}><div className="flex flex-wrap items-center justify-between gap-3"><span className={`text-[10px] font-semibold uppercase tracking-[.16em] ${muted}`}>{item.area} · {String(index+1).padStart(2,"0")}</span><span className={`rounded-full px-2.5 py-1 text-[10px] font-semibold ${statusStyles[item.status]}`}>{item.status}</span></div><h3 className="mt-3 text-base font-semibold">{item.title}</h3><p className={`mt-2 text-sm leading-6 ${muted}`}>{item.detail}</p><p className={`mt-4 border-t pt-3 font-mono text-[10px] leading-5 break-words ${dark ? "border-white/[0.07] text-slate-500" : "border-slate-100 text-slate-400"}`}>Evidence: {item.evidence}</p></article>)}</div>
          </section>

          <section id="architecture" className="scroll-mt-24">
            <div><p className="text-xs font-semibold uppercase tracking-[.18em] text-cyan-400">02 — Technical implementation</p><h2 className="mt-2 text-2xl font-semibold">A pipeline with explicit trust boundaries.</h2><p className={`mt-2 text-sm ${muted}`}>The following components exist in the repository; external service readiness is a separate validation step.</p></div>
            <div className={`mt-5 overflow-hidden rounded-2xl border p-5 sm:p-7 ${panel}`}>
              <div className="grid gap-3 md:grid-cols-5">
                {[
                  ["01","Sources","Slack · GitHub · Jira","database"],
                  ["02","Normalize","Python · Pydantic","layers"],
                  ["03","Orchestrate","Apache Airflow","route"],
                  ["04","Extract","LlamaIndex · Ollama","shield"],
                  ["05","Persist & query","Neo4j · Cypher","database"],
                ].map((step,i)=><div key={step[0]} className="relative"><div className={`rounded-xl border p-4 ${dark ? "border-white/10 bg-[#0c1421]" : "border-slate-200 bg-slate-50"}`}><span className="text-[10px] font-semibold text-cyan-400">{step[0]}</span><Icon name={step[3]} className="my-3 h-5 w-5 text-cyan-300"/><h3 className="text-sm font-semibold">{step[1]}</h3><p className={`mt-1 text-xs leading-5 ${muted}`}>{step[2]}</p></div>{i<4&&<span className={`absolute -right-3 top-1/2 z-10 hidden -translate-y-1/2 text-cyan-400 md:block`}>→</span>}</div>)}
              </div>
              <div className={`my-4 h-px ${dark ? "bg-white/10" : "bg-slate-200"}`}/>
              <div className="grid gap-3 md:grid-cols-2"><div className={`rounded-xl p-4 ${dark ? "bg-cyan-400/[0.06]" : "bg-cyan-50"}`}><p className="text-xs font-semibold text-cyan-500">Query layer</p><p className="mt-1 text-sm font-medium">Fixed, parameterized, read-only temporal Cypher</p></div><div className={`rounded-xl p-4 ${dark ? "bg-cyan-400/[0.06]" : "bg-cyan-50"}`}><p className="text-xs font-semibold text-cyan-500">Current user interface</p><p className="mt-1 text-sm font-medium">Next.js 15 · React 19 · TypeScript · Tailwind CSS 4</p></div></div>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[
              ["Backend","Python 3.12+ · FastAPI · Pydantic","backend"],
              ["Data & graph","Neo4j Community 5.26 · JSON snapshots","database"],
              ["AI extraction","LlamaIndex · Ollama integration (optional)","AI"],
              ["Automation & CI","Airflow DAG · GitHub Actions","CI"],
            ].map(([name,value,tag])=><div key={name} className={`rounded-xl border p-4 ${panel}`}><p className={`text-xs ${muted}`}>{name}</p><p className="mt-2 text-sm font-medium">{value}</p><span className="mt-3 inline-block rounded bg-slate-500/10 px-2 py-1 text-[10px] text-cyan-500">{tag}</span></div>)}</div>
          </section>

          <section id="showcase" className="scroll-mt-24">
            <p className="text-xs font-semibold uppercase tracking-[.18em] text-cyan-400">03 — Product showcase</p><h2 className="mt-2 text-2xl font-semibold">Existing interface, honestly represented.</h2><p className={`mt-2 max-w-2xl text-sm leading-6 ${muted}`}>The current product UI combines lexical evidence search with a source-linked investigation workspace. This review does not fabricate graph-canvas, timeline or AI-answer screens that are not implemented.</p>
            <div className={`mt-5 grid gap-4 lg:grid-cols-[1.2fr_.8fr]`}>
              <div className={`overflow-hidden rounded-2xl border ${panel}`}><div className={`flex items-center gap-2 border-b px-4 py-3 ${dark ? "border-white/10 bg-[#0c1421]" : "border-slate-200 bg-slate-50"}`}><span className="h-2 w-2 rounded-full bg-rose-400"/><span className="h-2 w-2 rounded-full bg-amber-400"/><span className="h-2 w-2 rounded-full bg-emerald-400"/><span className={`ml-2 text-[10px] ${muted}`}>Existing route · /</span></div><div className="p-5 sm:p-7"><p className="text-[10px] uppercase tracking-[.18em] text-cyan-400">Enterprise forensics / research prototype</p><h3 className="mt-2 text-2xl font-semibold">ChronoGraph</h3><h4 className="mt-7 text-lg font-medium">Evidence explorer</h4><p className={`mt-2 text-xs leading-5 ${muted}`}>Search historical Slack, GitHub and Jira records. Results are lexical matches, not AI-generated answers or verified graph relationships.</p><div className="mt-4 flex flex-wrap gap-2">{["AWS GCP migration","rollback concerns","pilot approval"].map(t=><span key={t} className={`rounded-lg border px-3 py-2 text-[10px] ${dark ? "border-white/10 bg-white/[0.03] text-slate-300" : "border-slate-200 bg-slate-50 text-slate-600"}`}>{t}</span>)}</div><div className={`mt-5 rounded-xl border p-3 ${dark ? "border-white/10 bg-[#0c1421]" : "border-slate-200 bg-slate-50"}`}><p className={`text-[10px] ${muted}`}>Search historical evidence</p><div className="mt-2 flex gap-2"><span className={`flex-1 rounded-lg border px-3 py-2 text-xs ${dark ? "border-white/10 text-slate-500" : "border-slate-200 text-slate-400"}`}>e.g. GCP pilot</span><span className="rounded-lg bg-cyan-300 px-3 py-2 text-xs font-semibold text-slate-950">Search</span></div></div><a href="/" className="mt-5 inline-flex items-center gap-2 text-xs font-semibold text-cyan-400">Open actual evidence explorer <Icon name="arrow" className="h-3 w-3"/></a></div></div>
              <div className="space-y-3"><div className={`rounded-2xl border p-5 ${panel}`}><div className="flex items-center gap-2 text-sm font-semibold"><Icon name="check" className="h-4 w-4 text-emerald-400"/>Implemented UI capabilities</div><ul className={`mt-3 space-y-2 text-xs leading-5 ${muted}`}><li>• Search input with 500-character bound</li><li>• Slack / GitHub / Jira source filter</li><li>• Example query shortcuts</li><li>• Chronological evidence result cards</li><li>• Loading and error states</li></ul></div><div className={`rounded-2xl border p-5 ${panel}`}><div className="flex items-center gap-2 text-sm font-semibold"><Icon name="clock" className="h-4 w-4 text-amber-400"/>Not shown as implemented</div><p className={`mt-3 text-xs leading-5 ${muted}`}>No graph canvas, timeline visualization, conversational answer panel or citation synthesis screen exists in the current frontend source.</p></div></div>
            </div>
          </section>

          <section id="roadmap" className="scroll-mt-24">
            <div><p className="text-xs font-semibold uppercase tracking-[.18em] text-cyan-400">04 — Next 11 days</p><h2 className="mt-2 text-2xl font-semibold">Turn retrieval into investigation.</h2><p className={`mt-2 text-sm ${muted}`}>A proposed sequence for Days 15–22. Priorities may change after integration and evaluation findings.</p></div>
            <div className="mt-6 space-y-3">{roadmap.map((item,index)=><div key={item.day} className={`grid gap-3 rounded-2xl border p-5 sm:grid-cols-[100px_1fr] sm:items-center ${panel}`}><div><span className="text-xs font-semibold text-cyan-400">DAYS</span><p className="mt-1 text-lg font-semibold">{item.day}</p></div><div><div className="flex flex-wrap items-center gap-2"><h3 className="text-sm font-semibold">{item.title}</h3>{index===0&&<span className="rounded-full bg-cyan-400/10 px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-cyan-300">Next up</span>}</div><p className={`mt-1 text-xs leading-5 ${muted}`}>{item.detail}</p></div></div>)}</div>
          </section>

          <section className={`rounded-2xl border p-5 sm:p-7 ${panel}`}><div className="flex flex-wrap items-center justify-between gap-4"><div><p className="text-xs font-semibold uppercase tracking-[.18em] text-cyan-400">Review conclusion</p><h2 className="mt-2 text-xl font-semibold">A credible foundation. The reasoning layer is next.</h2><p className={`mt-2 max-w-2xl text-sm leading-6 ${muted}`}>The first 18 days establish source normalization, evidence extraction boundaries, graph persistence, temporal retrieval and API orchestration retrieval. The remaining phase must prove end-to-end investigation quality with real citations, measured evaluation and controlled integrations.</p></div><a href="https://github.com/Uttej-0613/ChronoGraph/tree/Uttej" target="_blank" rel="noreferrer" className="inline-flex shrink-0 items-center gap-2 rounded-xl border px-4 py-3 text-sm font-medium hover:border-cyan-400/50">Review source <Icon name="arrow" className="h-4 w-4"/></a></div></section>

          <footer className={`flex flex-wrap justify-between gap-3 border-t pt-5 text-[10px] ${dark ? "border-white/10 text-slate-500" : "border-slate-200 text-slate-400"}`}><span>CHRONOGRAPH · MID-PROJECT REVIEW · DAY 18</span><span>Progress percentages describe schedule unless explicitly labelled otherwise.</span></footer>
        </div>
      </div>
    </div>
  </main>;
}
