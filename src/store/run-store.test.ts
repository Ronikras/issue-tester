import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { loadConfig, toRunConfiguration } from '../config/config.js';
import type { Run } from '../domain/run-record.js';
import { newRunId, redactSecrets, RunStore } from './run-store.js';

let directory = '';
afterEach(async () => {
  if (directory !== '') await rm(directory, { recursive: true, force: true });
});

async function sampleRun(id: string, title: string): Promise<Run> {
  const config = await loadConfig('issue-tester.config.json');
  return {
    id,
    mode: 'evaluation',
    issue: { repository: 'Ronikras/demo-shop', number: 3, title },
    startedAt: '2026-12-11T12:00:00.000Z',
    endedAt: null,
    outcome: null,
    statusLabel: null,
    limitReached: null,
    configuration: toRunConfiguration(config, '1.2'),
    analysis: null,
    test: null,
    executions: [],
    llmCalls: [],
    report: null,
  };
}

describe('RunStore (NFR3)', () => {
  it('saves one JSON file per run and lists the runs of an issue in order', async () => {
    directory = await mkdtemp(join(tmpdir(), 'runs-'));
    const store = new RunStore(directory);
    await store.save(await sampleRun('2026-12-11T12-00-00-000Z', 'first'));
    await store.save(await sampleRun('2026-12-11T13-00-00-000Z', 'second'));
    const runs = await store.listRuns(3);
    expect(runs.map((r) => r.issue.title)).toEqual(['first', 'second']);
    expect(runs[0]?.configuration.versionMap['1.2']).toBe('bugs-b');
  });

  it('never writes a token into the record (NFR2)', async () => {
    directory = await mkdtemp(join(tmpdir(), 'runs-'));
    const store = new RunStore(directory);
    const path = await store.save(await sampleRun('r1', 'leaked github_pat_ABC123_def and sk-or-v1-xyz'));
    const text = await readFile(path, 'utf8');
    expect(text).not.toContain('github_pat_');
    expect(text).not.toContain('sk-or-');
  });
});

describe('helpers', () => {
  it('redacts classic GitHub tokens too', () => {
    expect(redactSecrets('token ghp_abcdefghijklmnopqrstuvwxyz123456')).toBe('token [REDACTED]');
  });

  it('creates a file-safe run id', () => {
    expect(newRunId(new Date('2026-12-11T12:00:00.000Z'))).toBe('2026-12-11T12-00-00-000Z');
  });

  it('rejects a fixed version that is not in the version map', async () => {
    const config = await loadConfig('issue-tester.config.json');
    expect(() => toRunConfiguration(config, '9.9')).toThrow('not in versionMap');
  });
});
