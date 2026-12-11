/**
 * Run store: one JSON file per run (NFR3), under runs/issue-<number>/<run id>.json.
 */
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { Run } from '../domain/run-record.js';

/** Patterns that look like secrets; removed before anything is written (NFR2). */
const SECRET_PATTERNS: readonly RegExp[] = [
  /github_pat_[A-Za-z0-9_]+/g,
  /gh[pousr]_[A-Za-z0-9]{20,}/g,
  /sk-or-[A-Za-z0-9-]+/g,
];

/** Replaces anything that looks like a token or key with a placeholder. */
export function redactSecrets(text: string): string {
  return SECRET_PATTERNS.reduce((result, pattern) => result.replace(pattern, '[REDACTED]'), text);
}

/** Creates a sortable run id from the start time, for example 2026-12-11T12-00-00-000Z. */
export function newRunId(now: Date = new Date()): string {
  return now.toISOString().replace(/[:.]/g, '-');
}

/** Stores and reads run records in a local directory. */
export class RunStore {
  /** @param directory root directory of the run records */
  constructor(private readonly directory: string) {}

  /** Path of the record of a run. */
  pathOf(run: Pick<Run, 'id' | 'issue'>): string {
    return join(this.directory, `issue-${run.issue.number}`, `${run.id}.json`);
  }

  /** Writes (or overwrites) the record of a run, with secrets redacted. */
  async save(run: Run): Promise<string> {
    const path = this.pathOf(run);
    await mkdir(join(this.directory, `issue-${run.issue.number}`), { recursive: true });
    await writeFile(path, redactSecrets(JSON.stringify(run, null, 2)) + '\n', 'utf8');
    return path;
  }

  /** Reads all runs of an issue, oldest first. */
  async listRuns(issueNumber: number): Promise<Run[]> {
    const folder = join(this.directory, `issue-${issueNumber}`);
    const names = (await readdir(folder).catch(() => [])).filter((n) => n.endsWith('.json')).sort();
    return Promise.all(names.map(async (n) => JSON.parse(await readFile(join(folder, n), 'utf8')) as Run));
  }
}
