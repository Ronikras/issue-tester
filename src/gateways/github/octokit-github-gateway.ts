/**
 * Real GitHub gateway built on Octokit (GitHub REST API).
 *
 * It uses two fine-grained tokens, one per repository (Architecture, Security and permissions).
 * Besides offering only allowed methods, every HTTP request is checked against an allow-list of
 * routes and repositories before it is sent, so even a programming error cannot close an issue,
 * merge a pull request or touch another repository (NFR1).
 */
import { Octokit } from '@octokit/rest';
import type { StatusLabel } from '../../domain/run-record.js';
import {
  STATUS_LABELS,
  type GitHubGateway,
  type IssueComment,
  type IssueData,
  type TestPullRequest,
} from './github-gateway.js';

/** A repository given as owner and name. */
export interface RepoRef {
  owner: string;
  repo: string;
}

/** Settings of the real gateway. Tokens come from the environment, never from files (NFR2). */
export interface OctokitGatewayOptions {
  appRepo: RepoRef;
  testRepo: RepoRef;
  appToken: string;
  testToken: string;
}

/** Routes the application-repository client may call. */
export const APP_ROUTES: ReadonlySet<string> = new Set([
  'GET /repos/{owner}/{repo}/issues/{issue_number}',
  'GET /repos/{owner}/{repo}/issues/{issue_number}/comments',
  'POST /repos/{owner}/{repo}/issues/{issue_number}/comments',
  'POST /repos/{owner}/{repo}/issues/{issue_number}/labels',
  'DELETE /repos/{owner}/{repo}/issues/{issue_number}/labels/{name}',
]);

/** Routes the test-repository client may call. */
export const TEST_ROUTES: ReadonlySet<string> = new Set([
  'GET /repos/{owner}/{repo}',
  'GET /repos/{owner}/{repo}/git/ref/{ref}',
  'POST /repos/{owner}/{repo}/git/refs',
  'PUT /repos/{owner}/{repo}/contents/{path}',
  'POST /repos/{owner}/{repo}/pulls',
]);

/** Error thrown when code tries to send a request outside the allow-list. */
export class ForbiddenOperationError extends Error {
  override readonly name = 'ForbiddenOperationError';
}

/** Throws unless the request uses an allowed route on the expected repository. */
export function assertAllowed(
  options: { method?: string; url?: string; owner?: unknown; repo?: unknown },
  routes: ReadonlySet<string>,
  target: RepoRef,
): void {
  const route = `${options.method ?? 'GET'} ${options.url ?? ''}`;
  const sameRepo = options.owner === target.owner && options.repo === target.repo;
  if (!routes.has(route) || !sameRepo) {
    throw new ForbiddenOperationError(`GitHub operation not allowed: ${route} on ${String(options.owner)}/${String(options.repo)}`);
  }
}

function guardedClient(token: string, routes: ReadonlySet<string>, target: RepoRef): Octokit {
  const client = new Octokit({ auth: token, userAgent: 'issue-tester' });
  client.hook.before('request', (options) => assertAllowed(options, routes, target));
  return client;
}

/** GitHub gateway that talks to the real GitHub API. */
export class OctokitGitHubGateway implements GitHubGateway {
  private readonly app: Octokit;
  private readonly tests: Octokit;

  /** @param options repositories and their tokens */
  constructor(private readonly options: OctokitGatewayOptions) {
    this.app = guardedClient(options.appToken, APP_ROUTES, options.appRepo);
    this.tests = guardedClient(options.testToken, TEST_ROUTES, options.testRepo);
  }

  /** @inheritdoc */
  async getIssue(issueNumber: number): Promise<IssueData> {
    const { data } = await this.app.rest.issues.get({ ...this.options.appRepo, issue_number: issueNumber });
    const labels = data.labels.map((l) => (typeof l === 'string' ? l : (l.name ?? '')));
    return { number: data.number, title: data.title, body: data.body ?? '', labels, url: data.html_url };
  }

  /** Reads up to 100 comments; one page is enough for the prototype and avoids unlisted paging URLs. */
  async listComments(issueNumber: number): Promise<IssueComment[]> {
    const { data } = await this.app.rest.issues.listComments({
      ...this.options.appRepo,
      issue_number: issueNumber,
      per_page: 100,
    });
    return data.map((c) => ({ author: c.user?.login ?? '', body: c.body ?? '', createdAt: c.created_at }));
  }

  /** @inheritdoc */
  async postComment(issueNumber: number, body: string): Promise<string> {
    const { data } = await this.app.rest.issues.createComment({ ...this.options.appRepo, issue_number: issueNumber, body });
    return data.html_url;
  }

  /** @inheritdoc */
  async setStatusLabel(issueNumber: number, label: StatusLabel): Promise<void> {
    const issue = await this.getIssue(issueNumber);
    const stale = issue.labels.filter((l) => l !== label && (STATUS_LABELS as readonly string[]).includes(l));
    for (const name of stale) {
      await this.app.rest.issues.removeLabel({ ...this.options.appRepo, issue_number: issueNumber, name });
    }
    if (!issue.labels.includes(label)) {
      await this.app.rest.issues.addLabels({ ...this.options.appRepo, issue_number: issueNumber, labels: [label] });
    }
  }

  /** @inheritdoc */
  async openTestPullRequest(request: TestPullRequest): Promise<string> {
    const repo = this.options.testRepo;
    const { data: info } = await this.tests.rest.repos.get({ ...repo });
    const base = info.default_branch;
    const { data: ref } = await this.tests.rest.git.getRef({ ...repo, ref: `heads/${base}` });
    await this.tests.rest.git.createRef({ ...repo, ref: `refs/heads/${request.branch}`, sha: ref.object.sha });
    for (const file of request.files) {
      await this.tests.rest.repos.createOrUpdateFileContents({
        ...repo,
        path: file.path,
        branch: request.branch,
        message: `Add ${file.path}`,
        content: Buffer.from(file.content, 'utf8').toString('base64'),
      });
    }
    const { data: pr } = await this.tests.rest.pulls.create({
      ...repo,
      head: request.branch,
      base,
      title: request.title,
      body: request.body,
    });
    return pr.html_url;
  }
}
