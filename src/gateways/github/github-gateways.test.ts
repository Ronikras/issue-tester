import { describe, expect, it } from 'vitest';
import { DryRunGitHubGateway } from './dry-run-github-gateway.js';
import { MockGitHubGateway } from './mock-github-gateway.js';
import { APP_ROUTES, assertAllowed, ForbiddenOperationError, OctokitGitHubGateway } from './octokit-github-gateway.js';

const appRepo = { owner: 'Ronikras', repo: 'demo-shop' };
const testRepo = { owner: 'Ronikras', repo: 'demo-shop-tests' };

const issue = { number: 7, title: 'Cart total wrong', body: 'Steps...', labels: ['bug', 'needs-info'], url: 'u' };

describe('allow-list of the real gateway (NFR1)', () => {
  it('allows reading an issue of the application repository', () => {
    const options = { method: 'GET', url: '/repos/{owner}/{repo}/issues/{issue_number}', ...appRepo };
    expect(() => assertAllowed(options, APP_ROUTES, appRepo)).not.toThrow();
  });

  it('refuses closing an issue (PATCH) even on the right repository', () => {
    const options = { method: 'PATCH', url: '/repos/{owner}/{repo}/issues/{issue_number}', ...appRepo };
    expect(() => assertAllowed(options, APP_ROUTES, appRepo)).toThrow(ForbiddenOperationError);
  });

  it('refuses an allowed route on another repository', () => {
    const options = { method: 'POST', url: '/repos/{owner}/{repo}/issues/{issue_number}/comments', ...testRepo };
    expect(() => assertAllowed(options, APP_ROUTES, appRepo)).toThrow(ForbiddenOperationError);
  });

  it('blocks a merge before any network request is made', async () => {
    const gateway = new OctokitGitHubGateway({ appRepo, testRepo, appToken: 'x', testToken: 'y' });
    // Reach into the private client on purpose: the point is that even code that bypasses the interface is stopped.
    const client = (gateway as unknown as { tests: { rest: { pulls: { merge: (p: object) => Promise<unknown> } } } }).tests;
    await expect(client.rest.pulls.merge({ ...testRepo, pull_number: 1 })).rejects.toThrow(ForbiddenOperationError);
  });
});

describe('MockGitHubGateway', () => {
  it('keeps one status label and records writes', async () => {
    const github = new MockGitHubGateway().addIssue(issue);
    await github.setStatusLabel(7, 'retest-running');
    expect((await github.getIssue(7)).labels).toEqual(['bug', 'retest-running']);
    expect(github.writes).toEqual([{ kind: 'label', issueNumber: 7, label: 'retest-running' }]);
  });
});

describe('DryRunGitHubGateway (evaluation mode, FR12)', () => {
  it('reads through but never writes to the wrapped gateway', async () => {
    const inner = new MockGitHubGateway().addIssue(issue);
    const dry = new DryRunGitHubGateway(inner);
    expect((await dry.getIssue(7)).title).toBe('Cart total wrong');
    await dry.postComment(7, 'report');
    await dry.setStatusLabel(7, 'fix-verified');
    await dry.openTestPullRequest({ branch: 'b', title: 't', body: '', files: [] });
    expect(inner.writes).toEqual([]);
    expect(dry.suppressedWrites).toHaveLength(3);
  });
});
