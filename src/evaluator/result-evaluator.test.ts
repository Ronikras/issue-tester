import { describe, expect, it } from 'vitest';
import { attempts } from '../testing/fixtures.js';
import { caughtTheBug, evaluate } from './result-evaluator.js';
import { needsAnotherAttempt } from './rerun-policy.js';

const affected = (label: string, codes: string) => attempts('affected', label, codes);
const fixed = (codes: string) => attempts('fixed', '2.0', codes);

describe('evaluate: rows of Table 7', () => {
  it('fails on every affected version, passes on fixed: fix verified', () => {
    const run = [...affected('1.1', 'AAA'), ...affected('1.3', 'EEE'), ...fixed('P')];
    const e = evaluate(run, ['1.1', '1.3']);
    expect(e.outcome).toBe('fix-verified');
    expect(e.statusLabel).toBe('fix-verified');
    expect(e.reproducedOn).toEqual(['1.1', '1.3']);
  });

  it('fails on every affected version, fails at the check on fixed in all runs: probable defect', () => {
    const e = evaluate([...affected('1.1', 'AAA'), ...fixed('AAA')], ['1.1']);
    expect(e.outcome).toBe('probable-defect');
  });

  it('fails on every affected version, test error on fixed in all runs: inconclusive', () => {
    const e = evaluate([...affected('1.1', 'AAA'), ...fixed('EEE')], ['1.1']);
    expect(e.statusLabel).toBe('retest-inconclusive');
  });

  it('mix of test errors and failed checks on fixed is not a probable defect', () => {
    expect(evaluate([...affected('1.1', 'AAA'), ...fixed('AEA')], ['1.1']).outcome).toBe('inconclusive');
  });

  it('passes in all runs on every affected version: bug not reproduced', () => {
    const e = evaluate([...affected('1.1', 'PPP'), ...affected('1.4', 'PPP')], ['1.1', '1.4']);
    expect(e.outcome).toBe('bug-not-reproduced');
    expect(e.notReproducedOn).toEqual(['1.1', '1.4']);
  });

  it('fails on some affected versions and passes on others: partially reproduced', () => {
    const e = evaluate([...affected('1.1', 'AAA'), ...affected('1.4', 'PPP')], ['1.1', '1.4']);
    expect(e.outcome).toBe('partially-reproduced');
    expect(e.reproducedOn).toEqual(['1.1']);
    expect(e.notReproducedOn).toEqual(['1.4']);
  });

  it('results differ on an affected version: flaky, fixed version not needed', () => {
    const e = evaluate([...affected('1.1', 'AAA'), ...affected('1.3', 'APA')], ['1.1', '1.3']);
    expect(e.outcome).toBe('flaky');
    expect(e.flakyOn).toEqual(['1.3']);
  });

  it('fails on every affected version, results differ on fixed: flaky', () => {
    const e = evaluate([...affected('1.1', 'AAA'), ...fixed('AP')], ['1.1']);
    expect(e.outcome).toBe('flaky');
    expect(e.flakyOn).toEqual(['2.0']);
  });

  it('no executions at all (no usable test): inconclusive', () => {
    expect(evaluate([], ['1.1']).outcome).toBe('inconclusive');
  });

  it('an affected version named in the issue was not run: inconclusive', () => {
    expect(evaluate([...affected('1.1', 'AAA'), ...fixed('P')], ['1.1', '1.3']).outcome).toBe('inconclusive');
  });

  it('reproduced on all affected but fixed not run: inconclusive', () => {
    expect(evaluate(affected('1.1', 'AAA'), ['1.1']).outcome).toBe('inconclusive');
  });
});

describe('caughtTheBug: when a pull request is opened', () => {
  it('only for outcomes where the test failed on every affected version and is stable', () => {
    expect(caughtTheBug('fix-verified')).toBe(true);
    expect(caughtTheBug('probable-defect')).toBe(true);
    expect(caughtTheBug('partially-reproduced')).toBe(false);
    expect(caughtTheBug('flaky')).toBe(false);
  });
});

describe('needsAnotherAttempt', () => {
  it('accepts the expected pass on fixed after one run', () => {
    expect(needsAnotherAttempt(fixed('P'), 2)).toBe(false);
  });

  it('reruns a failure on fixed up to the limit', () => {
    expect(needsAnotherAttempt(fixed('A'), 2)).toBe(true);
    expect(needsAnotherAttempt(fixed('AAA'), 2)).toBe(false);
  });

  it('always reruns on affected versions up to the limit', () => {
    expect(needsAnotherAttempt(affected('1.1', 'A'), 2)).toBe(true);
    expect(needsAnotherAttempt(affected('1.1', 'PPP'), 2)).toBe(false);
  });

  it('needs a first attempt', () => {
    expect(needsAnotherAttempt([], 2)).toBe(true);
  });
});
