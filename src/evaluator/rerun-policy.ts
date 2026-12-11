/**
 * Rerun policy (Decision rules in Design, FR8).
 *
 * A result is accepted after one run only if it is the expected pass on the fixed version;
 * every other result is run again until the configured number of reruns is used up.
 */
import type { TestExecution } from '../domain/run-record.js';

/**
 * Decides whether one more attempt is needed on a version.
 *
 * @param attempts attempts made so far on this version, in order
 * @param maxReruns number of reruns allowed after the first run
 */
export function needsAnotherAttempt(attempts: readonly TestExecution[], maxReruns: number): boolean {
  const first = attempts[0];
  if (first === undefined) return true;
  if (first.version === 'fixed' && first.result === 'passed') return false;
  return attempts.length < 1 + maxReruns;
}
