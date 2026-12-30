// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { NextRequest } from 'next/server'
import { middleware } from '@/middleware'
import { INVITE_CODE_COOKIE, REFERRAL_CODE_COOKIE } from '@/lib/referral-code'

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

  it('captures a beta invitation code from ?code= and restores it on /signup', async () => {
    const betaCode = 'private-beta-code-AbCdEf1234567890'
    const landing = await middleware(request(`/beta?code=${betaCode}`))
    expect(landing.cookies.get(INVITE_CODE_COOKIE)?.value).toBe(betaCode)

    const signup = await middleware(request('/signup', { [INVITE_CODE_COOKIE]: betaCode }))
    expect(signup.status).toBe(307)
    expect(signup.headers.get('location')).toContain(`/signup?code=${betaCode}`)
  })

  it('captures ?invite= links as invitation codes', async () => {
    const response = await middleware(request('/?invite=private-beta-code-xyz'))
    expect(response.cookies.get(INVITE_CODE_COOKIE)?.value).toBe('private-beta-code-xyz')
  })

  it('never redirects the PWA manifest to login', async () => {
    const response = await middleware(request('/manifest.webmanifest'))
    expect(response.status).toBe(200)
    expect(response.headers.get('location')).toBeNull()
  })

  // Regression for the mobile blank screen: even if the matcher ever
  // matches everything again, the middleware itself must pass assets through.
  it('passes static assets through instead of redirecting to login', async () => {
    for (const path of [
      '/_next/static/chunks/webpack-51209497ed75a355.js',
      '/_next/static/css/8de63645cfc173b3.css',
      '/favicon.ico',
      '/logo.svg',
      '/icon-192.png',
    ]) {
      const response = await middleware(request(path))
      expect(response.status).toBe(200)
      expect(response.headers.get('location')).toBeNull()
    }
  })
})
