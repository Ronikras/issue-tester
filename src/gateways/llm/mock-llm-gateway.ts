/**
 * Mock LLM gateway that returns prepared answers in order (NFR4).
 */
import type { LlmGateway, LlmRequest, LlmResponse } from './llm-gateway.js';

/** Returns prepared answers and keeps the requests it received. */
export class MockLlmGateway implements LlmGateway {
  /** Requests received, for assertions in tests. */
  readonly requests: LlmRequest[] = [];

  /**
   * @param answers prepared answers, used one per call
   * @param costPerCall cost recorded for every call, to test the budget limit
   */
  constructor(
    private readonly answers: string[],
    private readonly costPerCall = 0,
  ) {}

  /** @inheritdoc */
  async complete(request: LlmRequest): Promise<LlmResponse> {
    this.requests.push(request);
    const content = this.answers.shift();
    if (content === undefined) throw new Error('MockLlmGateway: no prepared answer left');
    const call = {
      part: request.part,
      model: 'mock',
      inputTokens: 0,
      outputTokens: 0,
      cost: this.costPerCall,
      duration: 0,
    };
    return { content, call };
  }
}
