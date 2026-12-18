'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';

type Usage = {
  month: string;
  budget_inr: number;
  spent_inr: number;
  reserved_inr: number;
  remaining_inr: number;
  requests: number;
  input_tokens: number;
  output_tokens: number;
  successful_requests: number;
  failed_requests: number;
  cache_hit_ratio: number;
  average_processing_ms: number | null;
  providers: Record<string, { requests: number; estimated_cost_inr: number }>;
  features: Record<string, { requests: number; estimated_cost_inr: number }>;
  users: { user_id: string; requests: number; estimated_cost_inr: number }[];
  cost_note: string;
};

const inr = (value: number) => new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
}).format(value);

export default function AIUsagePage() {
  useSetTokenIfAvailable();
  const query = useQuery({
    queryKey: ['internal-ai-usage'],
    queryFn: () => api.get<Usage>('/internal/ai-usage'),
    staleTime: 30_000,
    retry: false,
  });

  if (query.isLoading) return <main className="mx-auto max-w-5xl p-6"><p className="text-sm text-muted-foreground">Loading internal AI usage…</p></main>;
  if (query.isError || !query.data) return <main className="mx-auto max-w-5xl p-6"><h1 className="text-2xl font-semibold">AI usage</h1><p className="mt-3 text-sm text-muted-foreground">This internal dashboard is unavailable or your account is not authorised.</p></main>;
  const data = query.data;
  const percent = data.budget_inr ? Math.min(100, data.spent_inr / data.budget_inr * 100) : 100;

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-4 sm:p-8">
      <header><p className="text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">Internal operations</p><h1 className="mt-2 text-3xl font-semibold tracking-tight">AI usage · {data.month}</h1></header>
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card><CardHeader className="pb-2"><CardTitle className="text-sm">Estimated spend</CardTitle></CardHeader><CardContent><p className="text-2xl font-semibold">{inr(data.spent_inr)}</p><Progress value={percent} className="mt-3 h-1.5"/><p className="mt-2 text-xs text-muted-foreground">of {inr(data.budget_inr)} monthly cap</p></CardContent></Card>
        <Metric title="Remaining" value={inr(data.remaining_inr)} />
        <Metric title="Requests" value={data.requests.toLocaleString('en-IN')} detail={`${data.successful_requests} succeeded · ${data.failed_requests} failed`} />
        <Metric title="Cache hits" value={`${(data.cache_hit_ratio * 100).toFixed(1)}%`} detail={data.average_processing_ms == null ? 'No timing data yet' : `Avg. ${data.average_processing_ms} ms`} />
      </section>
      <p className="text-xs text-muted-foreground">{data.input_tokens.toLocaleString('en-IN')} input tokens · {data.output_tokens.toLocaleString('en-IN')} output tokens recorded</p>
      <section className="grid gap-4 md:grid-cols-2">
        <Breakdown title="By provider" values={data.providers}/>
        <Breakdown title="By feature" values={data.features}/>
      </section>
      <Card><CardHeader><CardTitle className="text-base">Highest usage by user</CardTitle></CardHeader><CardContent className="space-y-3">{data.users.length ? data.users.map((row) => <div key={row.user_id} className="flex items-center justify-between gap-4 border-b border-border/50 pb-3 text-sm last:border-0"><span className="truncate font-mono text-xs">{row.user_id}</span><span className="shrink-0 text-muted-foreground">{row.requests} requests · {inr(row.estimated_cost_inr)}</span></div>) : <p className="text-sm text-muted-foreground">No hosted AI usage recorded this month.</p>}</CardContent></Card>
      <p className="text-xs text-muted-foreground">{data.cost_note} Confirm actual charges against provider invoices. Provider credits and currency fees may differ.</p>
    </main>
  );
}

function Metric({ title, value, detail }: { title: string; value: string; detail?: string }) {
  return <Card><CardHeader className="pb-2"><CardTitle className="text-sm">{title}</CardTitle></CardHeader><CardContent><p className="text-2xl font-semibold">{value}</p>{detail && <p className="mt-2 text-xs text-muted-foreground">{detail}</p>}</CardContent></Card>;
}

function Breakdown({ title, values }: { title: string; values: Record<string, { requests: number; estimated_cost_inr: number }> }) {
  const entries = Object.entries(values);
  return <Card><CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader><CardContent className="space-y-3">{entries.length ? entries.map(([name, value]) => <div key={name} className="flex items-center justify-between gap-3 border-b border-border/50 pb-3 text-sm last:border-0"><span className="capitalize">{name.replaceAll('_', ' ')}</span><span className="shrink-0 text-muted-foreground">{value.requests} · {inr(value.estimated_cost_inr)}</span></div>) : <p className="text-sm text-muted-foreground">No calls recorded.</p>}</CardContent></Card>;
}
