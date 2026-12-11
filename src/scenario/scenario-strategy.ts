/**
 * Base class of all scenarios (Strategy + Template Method).
 *
 * The orchestrator picks one strategy per scenario: bug fix (UC1) now, regression (UC2) and
 * new feature (UC3) in the bachelor's project. The fixed skeleton of a run lives here:
 * create the run record, run the scenario steps, turn a reached limit into an inconclusive
 * outcome and always save the record. A subclass implements only the scenario steps.
 */
import type { IssueRef, Outcome, Run, RunConfiguration, RunMode } from '../domain/run-record.js';
import { LABEL_BY_OUTCOME } from '../evaluator/result-evaluator.js';
import type { GitHubGateway } from '../gateways/github/github-gateway.js';
import { LimitReachedError, type LlmGateway, type LlmLedger } from '../gateways/llm/llm-gateway.js';
import { newRunId, type RunStore } from '../store/run-store.js';

/** Everything a scenario needs, injected by the composition root (inversion of control). */
export interface ScenarioContext {
  github: GitHubGateway;
  llm: LlmGateway;
  ledger: LlmLedger;
  store: RunStore;
  configuration: RunConfiguration;
  mode: RunMode;
  repository: string;
  /** Clock, injected so tests are deterministic. */
  now: () => Date;
}

/** Base class of a scenario. */
export abstract class ScenarioStrategy {
  /** @param context injected gateways, store and configuration */
  constructor(protected readonly context: ScenarioContext) {}

  /**
   * Runs the scenario for one issue and returns the saved run record.
   * The skeleton is fixed; subclasses implement {@link ScenarioStrategy.execute}.
   */
  async run(issueNumber: number): Promise<Run> {
    const run = this.createRun({ repository: this.context.repository, number: issueNumber, title: '' });
    try {
      await this.execute(run);
    } catch (error) {
      if (!(error instanceof LimitReachedError)) throw error;
      run.limitReached = error.limit;
      this.finishWith(run, 'inconclusive');
    } finally {
      run.endedAt = this.context.now().toISOString();
      run.llmCalls = [...this.context.ledger.calls];
      await this.context.store.save(run);
    }
    return run;
  }

  /** Scenario steps; must set the outcome through {@link ScenarioStrategy.finishWith}. */
  protected abstract execute(run: Run): Promise<void>;

  /**
   * True when the run may write to GitHub. In evaluation mode nothing is written: no comment,
   * no label and no pull request; the report stays only in the run record (FR12).
   */
  protected get writesToGitHub(): boolean {
    return this.context.mode === 'normal';
  }

  /** Sets the outcome and its status label on the run record. */
  protected finishWith(run: Run, outcome: Outcome): void {
    run.outcome = outcome;
    run.statusLabel = LABEL_BY_OUTCOME[outcome];
  }

  /** Throws LimitReachedError when the time limit of the run is exceeded (NFR7). */
  protected assertTimeLeft(run: Run): void {
    const elapsedSeconds = (this.context.now().getTime() - Date.parse(run.startedAt)) / 1000;
    if (elapsedSeconds > this.context.configuration.timeLimit) throw new LimitReachedError('run time');
  }

  private createRun(issue: IssueRef): Run {
    const started = this.context.now();
    return {
      id: newRunId(started),
      mode: this.context.mode,
      issue,
      startedAt: started.toISOString(),
      endedAt: null,
      outcome: null,
      statusLabel: null,
      limitReached: null,
      configuration: this.context.configuration,
      analysis: null,
      test: null,
      executions: [],
      llmCalls: [],
      report: null,
    };
  }
}
