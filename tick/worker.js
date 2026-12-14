// Starts the GitHub screen update every 10 minutes. GitHub's own schedule fires only a few times a day.
// Secret GH_DISPATCH_TOKEN: fine-grained token, repo fedarenchyk/tidbyt only, Actions: read and write.

const DISPATCH_URL = 'https://api.github.com/repos/fedarenchyk/tidbyt/actions/workflows/minsk.yml/dispatches';

export default {
  async scheduled(event, env, ctx) {
    if (!env.GH_DISPATCH_TOKEN) {
      console.log('GH_DISPATCH_TOKEN is not set, skipping');
      return;
    }
    const res = await fetch(DISPATCH_URL, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`,
        Accept: 'application/vnd.github+json',
        'User-Agent': 'tidbyt-tick',
        'X-GitHub-Api-Version': '2022-11-28',
      },
      body: JSON.stringify({ ref: 'main' }),
    });
    if (res.status !== 204) console.log(`dispatch failed: ${res.status} ${await res.text()}`);
  },
};
