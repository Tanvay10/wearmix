'use client';

import { useState } from 'react';
import { Check, Copy, Link2, UserPlus } from 'lucide-react';
import { api } from '@/lib/api';

type InvitationResponse = { invitation_link: string; expires_at: string };

export function BetaInviteCard() {
  const [inviteLink, setInviteLink] = useState('');
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function createInvite() {
    setBusy(true);
    setError('');
    setCopied(false);
    try {
      const result = await api.post<InvitationResponse>('/beta/invitations');
      setInviteLink(result.invitation_link);
    } catch {
      setError('An invite could not be created. Your beta may be full; please try again later.');
    } finally {
      setBusy(false);
    }
  }

  async function copyInvite() {
    try {
      await navigator.clipboard.writeText(inviteLink);
      setCopied(true);
    } catch {
      const input = document.getElementById('beta-invite-link') as HTMLInputElement | null;
      input?.focus();
      input?.select();
      setError('Copy is unavailable here. Select the invite link and copy it.');
    }
  }

  return (
    <section className="rounded-3xl border border-border/60 bg-card p-5 sm:p-6">
      <div className="flex items-start gap-3">
        <div className="rounded-xl bg-primary/10 p-2 text-primary"><UserPlus className="h-5 w-5" /></div>
        <div className="min-w-0 flex-1">
          <h2 className="font-serif text-xl font-semibold">Invite someone to Wearmix</h2>
          <p className="mt-1 text-sm text-muted-foreground">Create a private, single-use link for a friend. Each invite reserves one available beta place.</p>
        </div>
      </div>
      {inviteLink ? (
        <div className="mt-4 flex flex-col gap-2 sm:flex-row">
          <label className="sr-only" htmlFor="beta-invite-link">Your invite link</label>
          <input id="beta-invite-link" readOnly value={inviteLink} className="h-11 min-w-0 flex-1 rounded-xl border border-input bg-background px-3 text-sm" />
          <button type="button" onClick={copyInvite} className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-foreground px-4 text-sm font-medium text-background">
            {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}{copied ? 'Copied' : 'Copy link'}
          </button>
        </div>
      ) : (
        <button type="button" disabled={busy} onClick={createInvite} className="mt-4 inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-foreground px-4 text-sm font-medium text-background transition-opacity hover:opacity-90 disabled:opacity-50">
          <Link2 className="h-4 w-4" />{busy ? 'Creating link…' : 'Create invite link'}
        </button>
      )}
      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
      {inviteLink && <p className="mt-2 text-xs text-muted-foreground">This link expires in 30 days and can be used once.</p>}
    </section>
  );
}
