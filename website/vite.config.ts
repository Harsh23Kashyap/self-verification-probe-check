import { readFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";

// SITE_BASE is the path the host serves the site under; SITE_URL is the production address used for
// og:image, canonical and the sitemap (proposed, set again at deploy time).
const SITE_URL = (process.env.SITE_URL ?? "https://self-verification-probe-check.pages.dev/").replace(/\/?$/, "/");
const BASE = process.env.SITE_BASE ?? "./";

// The two latin font files the first screen draws with are preloaded, so the headline does not wait for the CSS.
const preloadFonts: Plugin = {
  name: "preload-fonts",
  transformIndexHtml(html, ctx) {
    // The saved trace in the hero window is inlined, so the first screen draws before data.json arrives;
    // so is the window's ground, the trace ladder drawn by build/ladder_ground.py.
    const data = JSON.parse(readFileSync("public/data.json", "utf8"));
    const hero = data.traces.find((t: { id: number }) => t.id === 0);
    const out = html.replaceAll("%SITE_URL%", SITE_URL).replace("<!--HERO_GROUND-->", readFileSync("build/hero-ground.svg", "utf8")).replace("<!--HERO_TRACE-->",
      `<script type="application/json" id="hero-trace">${JSON.stringify(hero).replace(/</g, "\\u003c")}</script>`);
    if (!ctx.bundle) return out;
    const files = Object.keys(ctx.bundle).filter((f) => /instrument-(serif-latin-400-normal|sans-latin-wght-normal).*\.woff2$/.test(f));
    return { html: out, tags: files.map((f) => ({ tag: "link", attrs: { rel: "preload", as: "font", type: "font/woff2", href: BASE + f, crossorigin: "" }, injectTo: "head" as const })) };
  },
};

export default defineConfig({
  base: BASE,
  plugins: [preloadFonts],
  build: { outDir: "dist", emptyOutDir: true, assetsInlineLimit: 0, rollupOptions: { input: { main: "index.html", notfound: "404.html" } } },
});
