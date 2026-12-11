/**
 * Run record: the data model of one run of the system (thesis, Figure 4).
 *
 * One JSON file is written per run (NFR3, NFR6). The reporter builds the issue comment
 * from this record only, so the report never states anything that was not recorded.
 */

/** Normal operation, or evaluation mode that skips the stop of FR3 and writes nothing to GitHub (FR12). */
export type RunMode = 'normal' | 'evaluation';

/** Final outcome of a run, by the decision rules of Table 7 plus the missing-information stop (A1). */
export type Outcome =
  | 'missing-information'
  | 'fix-verified'
  | 'probable-defect'
  | 'bug-not-reproduced'
  | 'partially-reproduced'
  | 'flaky'
  | 'inconclusive';

/** Status labels the system sets on the issue; exactly one is kept at a time (FR11). */
export type StatusLabel =
  | 'retest-running'
  | 'needs-info'
  | 'fix-verified'
  | 'probable-defect'
  | 'bug-not-reproduced'
  | 'partially-reproduced'
  | 'flaky'
  | 'retest-inconclusive';

/** The issue a run is about. */
export interface IssueRef {
  repository: string;
  number: number;
  title: string;
}

/** Copy of the configuration used by a run, so later changes of settings do not alter old records. */
export interface RunConfiguration {
  model: string;
  temperature: number;
  maxRepairs: number;
  maxReruns: number;
  /** Time limit of the whole run in seconds (NFR7). */
  timeLimit: number;
  /** LLM cost limit of the whole run in USD (NFR7). */
  costLimit: number;
  /** Maximum number of comments the run may post (NFR7). */
  commentLimit: number;
  /** Version label (for example "1.3") to branch name (for example "bugs-mix"). */
  versionMap: Record<string, string>;
  /** Version label of the fixed version. */
  fixedVersion: string;
}

/** A part of a testable bug issue (Table 2). */
export type IssuePart = 'stepsToReproduce' | 'expectedResult' | 'actualResult' | 'affectedVersions';

/** One step of the test plan produced by the issue analyst. */
export interface PlanStep {
  number: number;
  action: string;
}

/** Test plan: numbered steps, test data and the expected result that becomes the check. */
export interface TestPlan {
  preconditions: string[];
  steps: PlanStep[];
  testData: Record<string, string>;
  expectedResult: string;
}

/** Result of the issue analyst (FR2). */
export interface IssueAnalysis {
  isComplete: boolean;
  extractedParts: Partial<Record<IssuePart, string>>;
  missingParts: IssuePart[];
  testPlan: TestPlan | null;
  affectedVersions: string[];
}

/** One attempt of the healer to repair a test error (FR5). */
export interface RepairAttempt {
  number: number;
  errorMessage: string;
  /** False when the repair changed a check and was therefore rejected. */
  accepted: boolean;
}

/** The generated and frozen test. */
export interface GeneratedTest {
  path: string;
  contentHash: string;
  /** Test step number to plan step number; plan step null marks a step the generator added itself. */
  stepMapping: { testStep: number; planStep: number | null; description: string }[];
  repairCount: number;
  repairs: RepairAttempt[];
}

/** Assertion failure (the check did not hold) or test error (the test failed before its check). */
export type FailureKind = 'assertion' | 'testError';

/** One execution of the frozen test on one version. */
export interface TestExecution {
  version: 'affected' | 'fixed';
  versionLabel: string;
  branch: string;
  commit: string;
  browser: string;
  os: string;
  viewport: string;
  attempt: number;
  result: 'passed' | 'failed';
  failureKind: FailureKind | null;
  failingStep: string | null;
  /** Duration in milliseconds. */
  duration: number;
  tracePath: string | null;
}

/** One call of a model, by the analyst or by an agent (NFR3, NFR6). */
export interface LlmCall {
  part: 'analyst' | 'generator' | 'healer';
  model: string;
  inputTokens: number;
  outputTokens: number;
  /** Cost in USD as reported by OpenRouter. */
  cost: number;
  /** Duration in milliseconds. */
  duration: number;
}

/** The report built by the reporter; URLs stay null in evaluation mode. */
export interface Report {
  verdict: Outcome;
  text: string;
  commentUrl: string | null;
  pullRequestUrl: string | null;
}

/** A complete run record. */
export interface Run {
  id: string;
  mode: RunMode;
  issue: IssueRef;
  startedAt: string;
  endedAt: string | null;
  outcome: Outcome | null;
  statusLabel: StatusLabel | null;
  /** Name of the limit that ended the run, if any. */
  limitReached: string | null;
  configuration: RunConfiguration;
  analysis: IssueAnalysis | null;
  test: GeneratedTest | null;
  executions: TestExecution[];
  llmCalls: LlmCall[];
  report: Report | null;
}
