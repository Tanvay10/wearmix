// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { NextRequest } from 'next/server'
import { middleware } from '@/middleware'
import { REFERRAL_CODE_COOKIE } from '@/lib/referral-code'

function request(path: string, cookies: Record<string, string> = {}) {
  const headers = new Headers()
  if (Object.keys(cookies).length) {
    headers.set('cookie', Object.entries(cookies).map(([k, v]) => `${k}=${v}`).join('; '))
  }
  return new NextRequest(new URL(path, 'http://wardrobe.example.com'), { headers })
}

describe('referral link capture in middleware', () => {
  it('stores ?ref= from any landing page in a cookie', async () => {
    const response = await middleware(request('/?ref=abc12345'))
    expect(response.cookies.get(REFERRAL_CODE_COOKIE)?.value).toBe('ABC12345')
  })

  it('restores the code on /signup after navigation without ?ref', async () => {
    const response = await middleware(request('/signup', { [REFERRAL_CODE_COOKIE]: 'ABC12345' }))
    expect(response.status).toBe(307)
    expect(response.headers.get('location')).toContain('/signup?ref=ABC12345')
  })

  it('keeps an unauthenticated invite landing on another page attributed', async () => {
    const response = await middleware(request('/dashboard/wardrobe?ref=abc12345'))
    expect(response.status).toBe(307)
    expect(response.headers.get('location')).toContain('/login?callbackUrl=')
    expect(response.cookies.get(REFERRAL_CODE_COOKIE)?.value).toBe('ABC12345')
  })
})
