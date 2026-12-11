import { describe, expect, it } from 'vitest';
import { LimitReachedError, LlmLedger, MeteredLlmGateway, type LlmRequest } from './llm-gateway.js';
import { MockLlmGateway } from './mock-llm-gateway.js';
import { OpenRouterLlmGateway } from './openrouter-llm-gateway.js';

const request: LlmRequest = { part: 'analyst', messages: [{ role: 'user', content: 'issue text' }] };

describe('MeteredLlmGateway (NFR6, NFR7)', () => {
  it('records every call in the ledger', async () => {
    const ledger = new LlmLedger(1);
    const llm = new MeteredLlmGateway(new MockLlmGateway(['a', 'b'], 0.1), ledger);
    await llm.complete(request);
    await llm.complete(request);
    expect(ledger.calls).toHaveLength(2);
    expect(ledger.totalCost).toBeCloseTo(0.2);
  });

  it('refuses a call once the cost limit is used up', async () => {
    const ledger = new LlmLedger(0.15);
    const llm = new MeteredLlmGateway(new MockLlmGateway(['a', 'b', 'c'], 0.1), ledger);
    await llm.complete(request);
    await llm.complete(request);
    await expect(llm.complete(request)).rejects.toBeInstanceOf(LimitReachedError);
  });
});

describe('OpenRouterLlmGateway', () => {
  const answer = {
    model: 'openai/test-model',
    choices: [{ message: { content: '{"ok":true}' } }],
    usage: { prompt_tokens: 120, completion_tokens: 30, cost: 0.004 },
  };

  it('sends structured-output and provider settings, and reads usage and cost', async () => {
    let sentBody: Record<string, unknown> = {};
    let sentAuth = '';
    const fetchFn = (async (_url: string, init: RequestInit) => {
      sentBody = JSON.parse(String(init.body)) as Record<string, unknown>;
      sentAuth = new Headers(init.headers).get('Authorization') ?? '';
      return new Response(JSON.stringify(answer), { status: 200 });
    }) as typeof fetch;
    const llm = new OpenRouterLlmGateway({ apiKey: 'k', model: 'm', temperature: 0, provider: 'openai', fetchFn });
    const schema = { name: 'analysis', schema: { type: 'object' } };
    const response = await llm.complete({ ...request, responseSchema: schema });

    expect(sentAuth).toBe('Bearer k');
    expect(sentBody).toMatchObject({ model: 'm', provider: { order: ['openai'], allow_fallbacks: false } });
    expect(sentBody.response_format).toMatchObject({ type: 'json_schema', json_schema: { name: 'analysis', strict: true } });
    expect(response.content).toBe('{"ok":true}');
    expect(response.call).toMatchObject({ part: 'analyst', model: 'openai/test-model', inputTokens: 120, cost: 0.004 });
  });

  it('turns an error answer into an exception', async () => {
    const fetchFn = (async () =>
      new Response(JSON.stringify({ error: { message: 'no credits' } }), { status: 402 })) as typeof fetch;
    const llm = new OpenRouterLlmGateway({ apiKey: 'k', model: 'm', temperature: 0, fetchFn });
    await expect(llm.complete(request)).rejects.toThrow('no credits');
  });
});
