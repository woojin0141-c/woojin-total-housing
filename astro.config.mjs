import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';
import company from './src/data/company.json' with { type: 'json' };

export default defineConfig({
  site: company.siteUrl,
  output: 'static',
  integrations: [
    sitemap({
      filter: (page) => {
        if (page.includes('/upload')) return false;
        if (company.featureFlags?.visualEstimatorEnabled === false && page.includes('/estimate')) {
          return false;
        }
        return true;
      },
      lastmod: new Date(),
    }),
  ],
  vite: {
    plugins: [tailwindcss()],
  },
});
