import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { OpenRouterProvider } from '../src/providers/openai-compat.ts'
import { isTransient } from '../src/providers/provider.ts'

const reply = (args: string) =>
  Response.json({
    id: 'r', model: 'm', provider: 'Fireworks',
    choices: [{ finish_reason: 'tool_calls', message: { role: 'assistant', content: null, tool_calls: [{ id: 'c1', type: 'function', function: { name: 'submit_action', arguments: args } }] } }],
    usage: { prompt_tokens: 1, completion_tokens: 1 },
  })

/** A 200 whose connection drops after the headers. */
const cutOff = () =>
  new Response(new ReadableStream({ start: (c) => c.error(new TypeError('terminated')) }), { headers: { 'content-type': 'application/json' } })

describe('OpenRouter calls', () => {
  /** The bodies sent, and the replies still to give. */
  let sent: any[] = []
  let replies: (() => Response)[] = []

  beforeEach(() => {
    sent = []
    vi.stubEnv('OPENROUTER_API_KEY', 'test')
    vi.stubGlobal('fetch', async (_url: unknown, init: { body: string }) => {
      sent.push(JSON.parse(init.body))
      return replies.shift()!()
    })
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.unstubAllEnvs()
  })

  const session = () =>
    new OpenRouterProvider().createSession('deepseek/x', { system: 's', tools: [], finalTool: 'submit_action', hosts: ['fireworks'], maxPrice: { input: 0.3, output: 1.2 } })

  it('stays on the pinned host, cheapest tier first, never above list price', async () => {
    replies = [() => reply('{}')]
    await session().send('go')
    expect(sent[0].provider).toMatchObject({ only: ['fireworks'], sort: 'price' })
    expect(sent[0].provider.allow_fallbacks).toBeUndefined()
    expect(sent[0].provider.max_price.prompt).toBeCloseTo(0.303)
    expect(sent[0].provider.max_price.completion).toBeCloseTo(1.212)
  })

  it('sends a failed call once, and counts a dropped reply as an outage', async () => {
    replies = [() => new Response('{}', { status: 503 }), cutOff]
    const s = session()
    expect(isTransient(await s.send('go').catch((e) => e))).toBe(true)
    expect(sent).toHaveLength(1)
    expect(isTransient(await s.send('go').catch((e) => e))).toBe(true)
    expect(sent).toHaveLength(2)
  })

  it('does not resend broken tool arguments in the history', async () => {
    replies = [() => reply('{"action": "vo'), () => reply('{"action":"vote"}')]
    const s = session()
    expect((await s.send('go')).toolCall).toBeNull()
    expect((await s.send('again')).toolCall?.arguments).toEqual({ action: 'vote' })
    const history = sent[1].messages.find((m: any) => m.role === 'assistant')
    expect(history.tool_calls[0].function.arguments).toBe('{}')
  })
})
