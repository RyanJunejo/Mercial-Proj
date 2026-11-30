import { AnthropicProvider } from './anthropic.ts'
import { FakeProvider } from './fake.ts'
import { FireworksProvider, OpenRouterProvider } from './openai-compat.ts'
import type { Provider } from './provider.ts'

export type ProviderId = 'anthropic' | 'fireworks' | 'openrouter' | 'fake'

const providers: Record<ProviderId, Provider> = {
  anthropic: new AnthropicProvider(),
  fireworks: new FireworksProvider(),
  openrouter: new OpenRouterProvider(),
  fake: new FakeProvider(),
}

export function providerById(id: ProviderId): Provider {
  return providers[id]
}

export type { Provider, Session, SessionOptions, TokenUsage, Turn } from './provider.ts'
