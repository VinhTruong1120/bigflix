import type { NextConfig } from 'next';
const config: NextConfig = {
  output: 'standalone', poweredByHeader: false,
  webpack(config, { dev }) {
    // Polling avoids macOS file watcher limits in the shared coursework workspace.
    if (dev) config.watchOptions = { ...config.watchOptions, poll: 1000, aggregateTimeout: 300, ignored: ['**/node_modules/**', '**/.git/**', '**/.npm-cache/**'] };
    return config;
  },
};
export default config;
