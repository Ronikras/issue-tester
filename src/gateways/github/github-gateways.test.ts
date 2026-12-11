import { describe, expect, it } from 'vitest';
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
