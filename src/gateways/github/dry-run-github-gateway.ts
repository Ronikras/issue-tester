/**
 * Dry-run decorator for evaluation mode (FR12): reads go to the wrapped gateway,
 * writes are only recorded and never reach GitHub.
 */
import type { StatusLabel } from '../../domain/run-record.js';
import type { GitHubGateway, IssueComment, IssueData, TestPullRequest } from './github-gateway.js';
import type { RecordedWrite } from './mock-github-gateway.js';

/** Wraps a real gateway so that the system can read issues but writes nothing. */
export class DryRunGitHubGateway implements GitHubGateway {
  /** Writes that would have been made in normal mode. */
  readonly suppressedWrites: RecordedWrite[] = [];

  /** @param inner gateway used for reading */
  constructor(private readonly inner: GitHubGateway) {}

  /** @inheritdoc */
  getIssue(issueNumber: number): Promise<IssueData> {
    return this.inner.getIssue(issueNumber);
  }

  /** @inheritdoc */
  listComments(issueNumber: number): Promise<IssueComment[]> {
    return this.inner.listComments(issueNumber);
  }

  /** Records the comment instead of posting it; returns no URL. */
  async postComment(issueNumber: number, body: string): Promise<string> {
    this.suppressedWrites.push({ kind: 'comment', issueNumber, body });
    return '';
  }

  /** Records the label instead of setting it. */
  async setStatusLabel(issueNumber: number, label: StatusLabel): Promise<void> {
    this.suppressedWrites.push({ kind: 'label', issueNumber, label });
  }

  /** Records the pull request instead of opening it; returns no URL. */
  async openTestPullRequest(request: TestPullRequest): Promise<string> {
    this.suppressedWrites.push({ kind: 'pullRequest', request });
    return '';
  }
}
