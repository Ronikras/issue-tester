/**
 * Result evaluator: applies the decision rules of Table 7 to the executions of a frozen test.
 *
 * This is deliberately plain code, not a model: the same executions always give the same outcome.
 */
import type { Outcome, StatusLabel, TestExecution } from '../domain/run-record.js';

/** Summary of all attempts on one version. */
export type VersionVerdict = 'allFailed' | 'allPassed' | 'differs';

/** Outcome of a run together with the evidence the report needs. */
export interface Evaluation {
  outcome: Outcome;
  statusLabel: StatusLabel;
  /** Affected versions on which the test failed in every attempt. */
  reproducedOn: string[];
  /** Affected versions on which the test passed in every attempt. */
  notReproducedOn: string[];
  /** Versions on which the results differed between attempts. */
  flakyOn: string[];
}

/** Maps an outcome to the single status label set on the issue (FR11). */
export const LABEL_BY_OUTCOME: Readonly<Record<Outcome, StatusLabel>> = {
  'missing-information': 'needs-info',
  'fix-verified': 'fix-verified',
  'probable-defect': 'probable-defect',
  'bug-not-reproduced': 'bug-not-reproduced',
  'partially-reproduced': 'partially-reproduced',
  flaky: 'flaky',
  inconclusive: 'retest-inconclusive',
};

/** Summarises the attempts on one version. An empty list is treated as "differs" by callers never passing it. */
export function verdictOf(attempts: readonly TestExecution[]): VersionVerdict {
  const failed = attempts.filter((a) => a.result === 'failed').length;
  if (failed === attempts.length) return 'allFailed';
  if (failed === 0) return 'allPassed';
  return 'differs';
}

/** Groups executions of one kind (affected or fixed) by version label, keeping attempt order. */
export function groupByVersion(
  executions: readonly TestExecution[],
  kind: TestExecution['version'],
): Map<string, TestExecution[]> {
  const groups = new Map<string, TestExecution[]>();
  for (const execution of executions) {
    if (execution.version !== kind) continue;
    const list = groups.get(execution.versionLabel) ?? [];
    list.push(execution);
    groups.set(execution.versionLabel, list);
  }
  return groups;
}

function result(outcome: Outcome, versions: Omit<Evaluation, 'outcome' | 'statusLabel'>): Evaluation {
  return { outcome, statusLabel: LABEL_BY_OUTCOME[outcome], ...versions };
}

/**
 * Outcome on the fixed version, called only when the bug was reproduced on every affected version.
 * A probable defect needs the check to fail in every attempt; a test error in every attempt, or a
 * mix of test errors and failed checks, means the test itself cannot be trusted (inconclusive).
 */
export function fixedOutcome(attempts: readonly TestExecution[]): Outcome {
  if (attempts.length === 0) return 'inconclusive';
  const verdict = verdictOf(attempts);
  if (verdict === 'allPassed') return 'fix-verified';
  if (verdict === 'differs') return 'flaky';
  const allAssertions = attempts.every((a) => a.failureKind === 'assertion');
  return allAssertions ? 'probable-defect' : 'inconclusive';
}

/**
 * Evaluates all executions of a run by Table 7.
 *
 * @param executions every attempt on the affected versions and, if they were run, on the fixed version
 * @param expectedAffected affected version labels named in the issue; a missing one makes the run inconclusive
 */
export function evaluate(executions: readonly TestExecution[], expectedAffected: readonly string[]): Evaluation {
  const affected = groupByVersion(executions, 'affected');
  const verdicts = new Map([...affected].map(([label, attempts]) => [label, verdictOf(attempts)]));
  const labelsWith = (v: VersionVerdict): string[] => [...verdicts].filter(([, x]) => x === v).map(([l]) => l);
  const versions = {
    reproducedOn: labelsWith('allFailed'),
    notReproducedOn: labelsWith('allPassed'),
    flakyOn: labelsWith('differs'),
  };
  const allRun = expectedAffected.length > 0 && expectedAffected.every((label) => affected.has(label));
  if (!allRun) return result('inconclusive', versions);
  if (versions.flakyOn.length > 0) return result('flaky', versions);
  if (versions.reproducedOn.length === 0) return result('bug-not-reproduced', versions);
  if (versions.notReproducedOn.length > 0) return result('partially-reproduced', versions);

  const fixedAttempts = [...groupByVersion(executions, 'fixed').values()].flat();
  const outcome = fixedOutcome(fixedAttempts);
  const fixedLabel = fixedAttempts[0]?.versionLabel;
  if (outcome === 'flaky' && fixedLabel !== undefined) versions.flakyOn.push(fixedLabel);
  return result(outcome, versions);
}

/** True when the test is worth offering as a regression test in a pull request (FR10). */
export function caughtTheBug(outcome: Outcome): boolean {
  return outcome === 'fix-verified' || outcome === 'probable-defect';
}
