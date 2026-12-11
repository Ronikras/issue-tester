import { describe, expect, it } from 'vitest';
import { DryRunGitHubGateway } from './dry-run-github-gateway.js';
import { MockGitHubGateway } from './mock-github-gateway.js';

const issue = { number: 7, title: 'Cart total wrong', body: 'Steps...', labels: ['bug', 'needs-info'], url: 'u' };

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
