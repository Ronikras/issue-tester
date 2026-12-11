/**
 * Configuration of the system: repositories, version-to-branch map, model and limits.
 *
 * The file holds no secrets; tokens and the model key are read from the environment (NFR2).
 * The limits and model settings stay fixed for the whole evaluation.
 */
import { readFile } from 'node:fs/promises';
import { z } from 'zod';
import type { RunConfiguration } from '../domain/run-record.js';

const repoName = z.string().regex(/^[\w.-]+\/[\w.-]+$/, 'expected "owner/repo"');

/** Schema of issue-tester.config.json. */
export const configSchema = z.object({
  appRepository: repoName,
  testRepository: repoName,
  appRepositoryUrl: z.string().url(),
  versionMap: z.record(z.string(), z.string().min(1)),
  defaultFixedVersion: z.string(),
  model: z.object({
    name: z.string().min(1),
    temperature: z.number().min(0).max(2),
    provider: z.string().nullable(),
  }),
  limits: z.object({
    maxRepairs: z.number().int().min(0),
    maxReruns: z.number().int().min(0),
    timeLimitSeconds: z.number().positive(),
    costLimitUsd: z.number().positive(),
    commentLimit: z.number().int().min(0),
  }),
  runsDirectory: z.string().min(1),
});

/** Validated configuration. */
export type Config = z.infer<typeof configSchema>;

/** Secrets read from the environment. */
export interface Secrets {
  appToken: string;
  testToken: string;
  openRouterKey: string;
}

/** Reads and validates the configuration file. */
export async function loadConfig(path: string): Promise<Config> {
  const raw: unknown = JSON.parse(await readFile(path, 'utf8'));
  const config = configSchema.parse(raw);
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
