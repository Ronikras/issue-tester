/**
 * Real GitHub gateway built on Octokit (GitHub REST API).
 *
 * It uses two fine-grained tokens, one per repository (Architecture, Security and permissions).
 * The class offers only the allowed operations; what the tokens themselves cannot do is limited
 * by their permissions on GitHub (NFR1).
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

/** GitHub gateway that talks to the real GitHub API. */
export class OctokitGitHubGateway implements GitHubGateway {
  private readonly app: Octokit;
  private readonly tests: Octokit;

  /** @param options repositories and their tokens */
  constructor(private readonly options: OctokitGatewayOptions) {
    this.app = new Octokit({ auth: options.appToken, userAgent: 'issue-tester' });
    this.tests = new Octokit({ auth: options.testToken, userAgent: 'issue-tester' });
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
