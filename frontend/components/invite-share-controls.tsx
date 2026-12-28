'use client';

import { useState } from 'react';
import { Check, Copy, Mail, MessageCircle, MessageSquare, Send, Share2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';

/**
 * "Share link" control for the referral link: expands to per-app share
 * targets (WhatsApp, Telegram, X, Facebook, Email, SMS) plus copy-link.
 * Every channel is prefilled with a friendly invite message that includes the link.
 * Native share sheet is used first when the device offers it.
 */
export function InviteShareControls({ link }: { link: string }) {
  const t = useTranslations('settings.referral');
  const tc = useTranslations('common');
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState<'link' | 'message' | null>(null);

  const shareText = t('shareText', { link });
  const shareMessage = shareText.replace(link, '').trim();
  const encodedText = encodeURIComponent(shareText);
  const encodedMessage = encodeURIComponent(shareMessage);
  const encodedLink = encodeURIComponent(link);

  const copy = async (value: string, kind: 'link' | 'message') => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(kind);
      toast.success(t('copied'));
      window.setTimeout(() => setCopied(null), 2000);
    } catch {
      toast.error(tc('copyFailed'));
    }
  };

  const handleShare = async () => {
    if (typeof navigator !== 'undefined' && 'share' in navigator) {
      try {
        // Pass the message and URL separately so share targets (WhatsApp, iMessage,
        // Telegram...) attach the link without showing it twice.
        await navigator.share({ title: 'Wearmix', text: shareMessage, url: link });
        return;
      } catch {
        // User dismissed the sheet or it is unavailable — fall through to options.
      }
    }
    setOpen((value) => !value);
  };

  const apps = [
    {
      name: 'WhatsApp',
      href: `https://wa.me/?text=${encodedText}`,
      Icon: MessageCircle,
    },
    {
      name: 'Telegram',
      href: `https://t.me/share/url?url=${encodedLink}&text=${encodedMessage}`,
      Icon: Send,
    },
    {
      name: 'X',
      href: `https://twitter.com/intent/tweet?text=${encodedMessage}&url=${encodedLink}`,
      Icon: Share2,
    },
    {
      name: 'Facebook',
      href: `https://www.facebook.com/sharer/sharer.php?u=${encodedLink}&quote=${encodedMessage}`,
      Icon: Share2,
    },
    {
      name: 'Email',
      href: `mailto:?subject=${encodeURIComponent('Wearmix')}&body=${encodedText}`,
      Icon: Mail,
    },
    {
      name: 'SMS',
      href: `sms:?&body=${encodedText}`,
      Icon: MessageCircle,
    },
  ];

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <Button type="button" onClick={handleShare} disabled={!link} className="shrink-0 gap-2">
          <Share2 className="h-4 w-4" />
          {t('share')}
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => copy(link, 'link')}
          disabled={!link}
          className="shrink-0 gap-2"
        >
          {copied === 'link' ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
          <span className="hidden sm:inline">
            {copied === 'link' ? t('copied') : t('copy')}
          </span>
        </Button>
      </div>

      {open && (
        <div className="grid grid-cols-3 gap-2" role="group" aria-label={t('share')}>
          {apps.map(({ name, href, Icon }) => (
            <a
              key={name}
              href={href}
              target={href.startsWith('http') ? '_blank' : undefined}
              rel="noopener noreferrer"
              className="flex min-h-11 flex-col items-center justify-center gap-1 rounded-xl border border-border/70 bg-background px-2 py-2 text-xs font-medium transition-colors hover:border-primary/40 hover:bg-accent"
            >
              <Icon className="h-5 w-5 text-primary" />
              {name}
            </a>
          ))}
          <button
            type="button"
            onClick={() => copy(shareText, 'message')}
            className="flex min-h-11 flex-col items-center justify-center gap-1 rounded-xl border border-border/70 bg-background px-2 py-2 text-xs font-medium transition-colors hover:border-primary/40 hover:bg-accent"
          >
            {copied === 'message' ? (
              <Check className="h-5 w-5 text-primary" />
            ) : (
              <MessageSquare className="h-5 w-5 text-primary" />
            )}
            {t('copyMessage')}
          </button>
        </div>
      )}
    </div>
  );
}
