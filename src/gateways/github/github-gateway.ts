/**
 * GitHub gateway: the only way the system talks to GitHub (Architecture, Figure 6).
 *
 * The interface offers only the operations on the allow-list. There is deliberately no
 * operation to close an issue, merge a pull request or change product code (principle 2, NFR1).
 */
import type { StatusLabel } from '../../domain/run-record.js';

/** An issue as read from the application repository. */
export interface IssueData {
  number: number;
  title: string;
  body: string;
  labels: string[];
  url: string;
}

/** A comment on an issue. */
export interface IssueComment {
  author: string;
  body: string;
  createdAt: string;
}

/** A file to commit in the test repository. */
export interface TestFile {
  path: string;
  content: string;
}

/** A pull request with new tests in the test repository (FR10). */
export interface TestPullRequest {
  /** Name of the new branch, created from the default branch. */
  branch: string;
  title: string;
  body: string;
  files: TestFile[];
}

/** Status labels managed by the system; setting one removes the others (FR11). */
export const STATUS_LABELS: readonly StatusLabel[] = [
  'retest-running',
  'needs-info',
  'fix-verified',
  'probable-defect',
  'bug-not-reproduced',
  'partially-reproduced',
  'flaky',
  'retest-inconclusive',
];

/** Allowed GitHub operations. Implemented by the real (Octokit), dry-run and mock gateways. */
export interface GitHubGateway {
  /** Reads an issue of the application repository. */
  getIssue(issueNumber: number): Promise<IssueData>;
  /** Reads all comments of an issue, oldest first. */
  listComments(issueNumber: number): Promise<IssueComment[]>;
  /** Posts a comment and returns its URL. */
  postComment(issueNumber: number, body: string): Promise<string>;
  /** Replaces the current status label of the issue with the given one; other labels stay. */
  setStatusLabel(issueNumber: number, label: StatusLabel): Promise<void>;
  /** Creates a branch with the files in the test repository, opens a pull request and returns its URL. */
  openTestPullRequest(request: TestPullRequest): Promise<string>;
}
