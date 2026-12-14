'use client';

import { FormEvent, useState } from 'react';
import { MessageSquareText } from 'lucide-react';
import { api } from '@/lib/api';

export function BetaFeedbackForm() {
  const [message, setMessage] = useState('');
  const [category, setCategory] = useState<'bug' | 'idea' | 'other'>('idea');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api.post('/beta/feedback', { category, message });
      setMessage('');
      setSent(true);
    } catch {
      setError('Feedback could not be sent. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-3xl border border-border/60 bg-card p-5 sm:p-6">
      <div className="flex items-start gap-3">
        <div className="rounded-xl bg-primary/10 p-2 text-primary"><MessageSquareText className="h-5 w-5" /></div>
        <div><h2 className="font-serif text-xl font-semibold">Help shape Wearmix</h2><p className="mt-1 text-sm text-muted-foreground">Your notes go directly to the beta team.</p></div>
      </div>
      <form onSubmit={submit} className="mt-4 grid gap-3 sm:grid-cols-[150px_1fr_auto]">
        <label className="sr-only" htmlFor="beta-feedback-type">Feedback type</label>
        <select id="beta-feedback-type" value={category} onChange={(event) => setCategory(event.target.value as typeof category)} className="h-11 rounded-xl border border-input bg-background px-3 text-sm">
          <option value="idea">Idea</option><option value="bug">Something is broken</option><option value="other">Other</option>
        </select>
        <label className="sr-only" htmlFor="beta-feedback-message">Your feedback</label>
        <input id="beta-feedback-message" required minLength={5} maxLength={5000} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="What should we improve?" className="h-11 min-w-0 rounded-xl border border-input bg-background px-3 text-sm" />
        <button disabled={busy} className="h-11 rounded-xl bg-foreground px-4 text-sm font-medium text-background disabled:opacity-50">{busy ? 'Sending…' : 'Send feedback'}</button>
      </form>
      {sent && <p role="status" className="mt-3 text-sm text-muted-foreground">Thanks — your feedback was received.</p>}
      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
    </section>
  );
}
