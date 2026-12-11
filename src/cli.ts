/**
 * Command-line entry point (FR1): starts the system manually for one bug issue.
 *
 *   npm start -- --issue 12 --fixed 1.2 [--mode evaluation] [--config issue-tester.config.json]
 *
 * The bug fix scenario is wired in here once it is implemented; for now the command
 * validates its arguments and the configuration.
 */
import { parseArgs } from 'node:util';
import { loadConfig, toRunConfiguration } from './config/config.js';
import type { RunMode } from './domain/run-record.js';

/** Parsed command-line arguments. */
export interface CliArguments {
  issue: number;
  fixedVersion: string | undefined;
  mode: RunMode;
  configPath: string;
}

/** Parses and validates the command-line arguments. */
export function parseCliArguments(argv: string[]): CliArguments {
  const { values } = parseArgs({
    args: argv,
    options: {
      issue: { type: 'string' },
      fixed: { type: 'string' },
      mode: { type: 'string', default: 'normal' },
      config: { type: 'string', default: 'issue-tester.config.json' },
    },
  });
  const issue = Number(values.issue);
  if (!Number.isInteger(issue) || issue <= 0) throw new Error('--issue must be a positive issue number');
  if (values.mode !== 'normal' && values.mode !== 'evaluation') throw new Error('--mode must be normal or evaluation');
  return { issue, fixedVersion: values.fixed, mode: values.mode, configPath: values.config };
}

async function main(): Promise<void> {
  const args = parseCliArguments(process.argv.slice(2));
  const config = await loadConfig(args.configPath);
  const configuration = toRunConfiguration(config, args.fixedVersion ?? config.defaultFixedVersion);
  console.log(`Issue #${args.issue}, mode ${args.mode}, fixed version ${configuration.fixedVersion}`);
  console.log('The bug fix scenario is not implemented yet.');
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : error);
  process.exitCode = 1;
});
