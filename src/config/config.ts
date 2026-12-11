/**
 * Configuration of the system: repositories, version-to-branch map, model and limits.
 *
 * The file holds no secrets; tokens and the model key are read from the environment (NFR2).
 * The limits and model settings stay fixed for the whole evaluation.
 */
import { readFile } from 'node:fs/promises';
import type { RunConfiguration } from '../domain/run-record.js';

/** Contents of issue-tester.config.json. */
export interface Config {
  /** Application repository as "owner/repo". */
  appRepository: string;
  /** Test repository as "owner/repo". */
  testRepository: string;
  appRepositoryUrl: string;
  /** Version label (for example "1.3") to branch name (for example "bugs-mix"). */
  versionMap: Record<string, string>;
  defaultFixedVersion: string;
  model: { name: string; temperature: number; provider: string | null };
  limits: {
    maxRepairs: number;
    maxReruns: number;
    timeLimitSeconds: number;
    costLimitUsd: number;
    commentLimit: number;
  };
  runsDirectory: string;
}

/** Secrets read from the environment. */
export interface Secrets {
  appToken: string;
  testToken: string;
  openRouterKey: string;
}

/** Reads the configuration file and checks that the default fixed version is mapped to a branch. */
export async function loadConfig(path: string): Promise<Config> {
  const config = JSON.parse(await readFile(path, 'utf8')) as Config;
  if (config.versionMap[config.defaultFixedVersion] === undefined) {
    throw new Error(`defaultFixedVersion ${config.defaultFixedVersion} is not in versionMap`);
  }
  return config;
}

/** Reads the secrets the given mode needs; evaluation mode needs no token for the test repository. */
export function readSecrets(env: NodeJS.ProcessEnv, needsTestToken: boolean): Secrets {
  const get = (name: string, required: boolean): string => {
    const value = env[name] ?? '';
    if (required && value === '') throw new Error(`Environment variable ${name} is not set`);
    return value;
  };
  return {
    appToken: get('GITHUB_TOKEN_APP', true),
    testToken: get('GITHUB_TOKEN_TESTS', needsTestToken),
    openRouterKey: get('OPENROUTER_API_KEY', true),
  };
}

/** Builds the copy of the configuration that is stored in a run record. */
export function toRunConfiguration(config: Config, fixedVersion: string): RunConfiguration {
  if (config.versionMap[fixedVersion] === undefined) {
    throw new Error(`Fixed version ${fixedVersion} is not in versionMap`);
  }
  return {
    model: config.model.name,
    temperature: config.model.temperature,
    maxRepairs: config.limits.maxRepairs,
    maxReruns: config.limits.maxReruns,
    timeLimit: config.limits.timeLimitSeconds,
    costLimit: config.limits.costLimitUsd,
    commentLimit: config.limits.commentLimit,
    versionMap: { ...config.versionMap },
    fixedVersion,
  };
}
