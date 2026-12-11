/**
 * LLM gateway: the only holder of the model key (Architecture, Figure 6).
 *
 * Every call is recorded as an LlmCall with tokens, cost and duration (NFR3, NFR6), and the
 * running cost is checked against the limit of the run before each call (NFR7).
 */
import type { LlmCall } from '../../domain/run-record.js';

/** One chat message. */
export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

/** A request to the model. */
export interface LlmRequest {
  part: LlmCall['part'];
  messages: ChatMessage[];
  /** JSON schema for structured output; the answer is then valid JSON of this shape. */
  responseSchema?: { name: string; schema: Record<string, unknown> };
}

/** The model's answer and the record of the call. */
export interface LlmResponse {
  content: string;
  call: LlmCall;
}

/** Interface of the gateway; implemented by the OpenRouter and the mock gateway. */
export interface LlmGateway {
  /** Sends one request and returns the answer. */
  complete(request: LlmRequest): Promise<LlmResponse>;
}

/** Thrown when a run limit is reached; the orchestrator ends the run as inconclusive. */
export class LimitReachedError extends Error {
  override readonly name = 'LimitReachedError';

  /** @param limit name of the limit, shown in the report */
  constructor(readonly limit: string) {
    super(`Limit reached: ${limit}`);
  }
}

/**
 * Collects the LLM calls of one run and enforces its cost limit.
 * Agents that run in a separate client report their usage here too.
 */
export class LlmLedger {
  /** Calls in the order they were made. */
  readonly calls: LlmCall[] = [];

  /** @param costLimit maximum LLM cost of the run in USD */
  constructor(private readonly costLimit: number) {}

  /** Total cost so far in USD. */
  get totalCost(): number {
    return this.calls.reduce((sum, call) => sum + call.cost, 0);
  }

  /** Throws LimitReachedError when the cost limit is already used up. */
  assertBudget(): void {
    if (this.totalCost >= this.costLimit) throw new LimitReachedError('LLM cost');
  }

  /** Records a finished call. */
  record(call: LlmCall): void {
    this.calls.push(call);
  }
}

/**
 * Decorator that records every call of the wrapped gateway in the ledger and checks the budget first.
 */
export class MeteredLlmGateway implements LlmGateway {
  /**
   * @param inner gateway that actually calls the model
   * @param ledger ledger of the current run
   */
  constructor(
    private readonly inner: LlmGateway,
    private readonly ledger: LlmLedger,
  ) {}

  /** @inheritdoc */
  async complete(request: LlmRequest): Promise<LlmResponse> {
    this.ledger.assertBudget();
    const response = await this.inner.complete(request);
    this.ledger.record(response.call);
    return response;
  }
}
