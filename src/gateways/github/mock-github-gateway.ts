/**
 * In-memory GitHub gateway for tests without network calls (NFR4).
 */
import type { StatusLabel } from '../../domain/run-record.js';
import {
  STATUS_LABELS,
  type GitHubGateway,
  type IssueComment,
  type IssueData,
  type TestPullRequest,
} from './github-gateway.js';

/** A write operation recorded by the mock, so tests can assert what the system would have done. */
export type RecordedWrite =
  | { kind: 'comment'; issueNumber: number; body: string }
  | { kind: 'label'; issueNumber: number; label: StatusLabel }
  | { kind: 'pullRequest'; request: TestPullRequest };

/** Mock gateway holding prepared issues and recording every write. */
export class MockGitHubGateway implements GitHubGateway {
  /** Every write in the order it happened. */
  readonly writes: RecordedWrite[] = [];
  private readonly issues = new Map<number, IssueData>();
  private readonly comments = new Map<number, IssueComment[]>();

  /** Adds a prepared issue with optional comments. */
  addIssue(issue: IssueData, comments: IssueComment[] = []): this {
    this.issues.set(issue.number, { ...issue, labels: [...issue.labels] });
    this.comments.set(issue.number, [...comments]);
    return this;
  }

  /** @inheritdoc */
  async getIssue(issueNumber: number): Promise<IssueData> {
    const issue = this.issues.get(issueNumber);
    if (issue === undefined) throw new Error(`Issue #${issueNumber} not found`);
    return { ...issue, labels: [...issue.labels] };
  }

  /** @inheritdoc */
  async listComments(issueNumber: number): Promise<IssueComment[]> {
    return [...(this.comments.get(issueNumber) ?? [])];
  }

  /** @inheritdoc */
  async postComment(issueNumber: number, body: string): Promise<string> {
    this.writes.push({ kind: 'comment', issueNumber, body });
    const list = this.comments.get(issueNumber) ?? [];
    list.push({ author: 'issue-tester', body, createdAt: new Date(0).toISOString() });
    this.comments.set(issueNumber, list);
    return `mock://issues/${issueNumber}#comment-${list.length}`;
  }

  /** @inheritdoc */
  async setStatusLabel(issueNumber: number, label: StatusLabel): Promise<void> {
    this.writes.push({ kind: 'label', issueNumber, label });
    const issue = await this.getIssue(issueNumber);
    const kept = issue.labels.filter((l) => !(STATUS_LABELS as readonly string[]).includes(l));
    this.issues.set(issueNumber, { ...issue, labels: [...kept, label] });
  }

  /** @inheritdoc */
  async openTestPullRequest(request: TestPullRequest): Promise<string> {
    this.writes.push({ kind: 'pullRequest', request });
    return `mock://pulls/${request.branch}`;
  }
}
