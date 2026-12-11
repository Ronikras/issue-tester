/**
 * LLM gateway that calls models through OpenRouter's OpenAI-compatible chat API.
 */
import type { LlmCall } from '../../domain/run-record.js';
import type { LlmGateway, LlmRequest, LlmResponse } from './llm-gateway.js';

/** Settings of the OpenRouter gateway. */
export interface OpenRouterOptions {
  /** Read from OPENROUTER_API_KEY; never written to logs or the run record (NFR2). */
  apiKey: string;
  model: string;
  temperature: number;
  /** Provider to pin in routing, so all calls of the evaluation go to the same provider. */
  provider?: string;
  /** Injected for tests. */
  fetchFn?: typeof fetch;
}

/** Part of the OpenRouter answer the gateway reads. */
export interface OpenRouterAnswer {
  model?: string;
  choices?: { message?: { content?: string } }[];
  usage?: { prompt_tokens?: number; completion_tokens?: number; cost?: number };
  error?: { message?: string };
}

/** Turns OpenRouter's usage block into the LlmCall of the run record. */
export function toLlmCall(answer: OpenRouterAnswer, request: LlmRequest, model: string, duration: number): LlmCall {
  const usage = answer.usage ?? {};
  return {
    part: request.part,
    model: answer.model ?? model,
    inputTokens: usage.prompt_tokens ?? 0,
    outputTokens: usage.completion_tokens ?? 0,
    cost: usage.cost ?? 0,
    duration,
  };
}

const ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions';

/** Calls the configured model through OpenRouter. */
export class OpenRouterLlmGateway implements LlmGateway {
  /** @param options model settings and key */
  constructor(private readonly options: OpenRouterOptions) {}

  /** Builds the request body; exposed for tests. */
  buildBody(request: LlmRequest): Record<string, unknown> {
    const { model, temperature, provider } = this.options;
    // Usage with tokens and cost is returned in every response, no extra parameter is needed.
    const body: Record<string, unknown> = { model, temperature, messages: request.messages };
    if (provider !== undefined) body.provider = { order: [provider], allow_fallbacks: false };
    if (request.responseSchema !== undefined) {
      body.response_format = {
        type: 'json_schema',
        json_schema: { name: request.responseSchema.name, strict: true, schema: request.responseSchema.schema },
      };
    }
    return body;
  }

  /** @inheritdoc */
  async complete(request: LlmRequest): Promise<LlmResponse> {
    const started = Date.now();
    const fetchFn = this.options.fetchFn ?? fetch;
    const response = await fetchFn(ENDPOINT, {
      method: 'POST',
      headers: { Authorization: `Bearer ${this.options.apiKey}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(this.buildBody(request)),
    });
    const answer = (await response.json()) as OpenRouterAnswer;
    const content = answer.choices?.[0]?.message?.content;
    if (!response.ok || content === undefined) {
      throw new Error(`OpenRouter call failed (${response.status}): ${answer.error?.message ?? 'no content'}`);
    }
    const call = toLlmCall(answer, request, this.options.model, Date.now() - started);
    return { content, call };
  }
}
