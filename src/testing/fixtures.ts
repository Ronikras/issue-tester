/**
 * Builders of run-record objects for unit tests. Not part of the production build.
 */
import type { FailureKind, TestExecution } from '../domain/run-record.js';

/** Shorthand for one attempt: "P" passed, "A" failed at the check, "E" test error. */
export type AttemptCode = 'P' | 'A' | 'E';

const FAILURE: Record<AttemptCode, FailureKind | null> = { P: null, A: 'assertion', E: 'testError' };

/** Builds the attempts on one version from a string such as "AAA" or "PE". */
export function attempts(version: TestExecution['version'], label: string, codes: string): TestExecution[] {
  return [...codes].map((code, index) => {
    const kind = FAILURE[code as AttemptCode];
    return {
      version,
      versionLabel: label,
      branch: `branch-${label}`,
      commit: '0000000',
      browser: 'chromium',
      os: 'linux',
      viewport: '1280x720',
      attempt: index + 1,
      result: kind === null ? 'passed' : 'failed',
      failureKind: kind,
      failingStep: kind === null ? null : 'step 3',
      duration: 1000,
      tracePath: null,
    };
  });
}
