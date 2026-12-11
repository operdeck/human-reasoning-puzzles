// The post-build step is a build script, but every page it writes is a string, so the
// pages are checked here by rendering them from a small fixture index and comparing the
// text, without running vite or a Python export.
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  analyticsAddress,
  analyticsTags,
  appManifest,
  APP_NAME,
  APP_SHORT_NAME,
  buildDate,
  DEFAULT_SITE,
  MURDOKU_CREDIT,
  precacheEntries,
  prerender,
  puzzleId,
  renderPages,
  REPO,
  rootPath,
  serviceWorker,
  siteAddress,
  SITE_NAME,
  sitemapDate,
  verificationTags,
} from "./prerender.mjs";

const murdoku = {
  id: "first-case",
  title: "The first case",
  family: "murdoku",
  familyLabel: "Murdoku",
  section: "Murdoku · Demo",
  size: [4, 4],
  grade: "single",
  rules: ["Place every suspect so nobody shares a row or column & keep to the clues."],
};

const sudoku = {
  id: "sudoku_1",
  title: "Sudoku 1 & friends",
  family: "sudoku",
  familyLabel: "Sudoku",
  section: "Sudoku",
  size: [9, 9],
  grade: "relations",
  rules: ["Fill the grid so every row, column and box contains each digit once."],
};

const index = { license: "All rights reserved.", puzzles: [murdoku, sudoku] };

// A fixed build date keeps the sitemap assertions (and diffs) stable.
const TODAY = "2026-11-08";

const shell = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>Human reasoning puzzles</title>
    <link rel="stylesheet" href="./assets/index-abc.css" />
    <script type="module" crossorigin src="./assets/index-abc.js"></script>
  </head>
  <body><main id="app"></main></body>
</html>
`;

const render = (site = DEFAULT_SITE, built = shell, lastmod = TODAY) =>
  renderPages({ index, built, site, lastmod });
const pageFor = (files: { path: string; contents: string }[], wanted: string) =>
  files.find((file) => file.path === wanted)?.contents ?? "";

describe("renderPages", () => {
  it("writes the home page, the Murdoku landing page, one page per puzzle, a sitemap, robots and the manifest", () => {
    expect(render().map((file) => file.path)).toEqual([
      "index.html",
      "murdoku/index.html",
      "p/first-case/index.html",
      "p/sudoku_1/index.html",
      "404.html",
      "sitemap.xml",
      "robots.txt",
      "manifest.json",
    ]);
  });

  it("keeps the built app's own tags on the home page and lists every puzzle", () => {
    const home = pageFor(render(), "index.html");
    expect(home).toContain('src="./assets/index-abc.js"');
    expect(home).toContain('href="./assets/index-abc.css"');
    expect(home).toContain("<title>Human reasoning puzzles – play Murdoku, Sudoku, Queens and more online</title>");
    expect(home).toContain(`Play 2 free logic puzzles offline or online`);
    expect(home).toContain('<main id="app">');
    expect(home).toContain('<a href="p/first-case/">The first case</a>');
    expect(home).toContain('<a href="p/sudoku_1/">Sudoku 1 &amp; friends</a>');
    expect(home).toContain('<span class="meta">4×4 · Forced moves</span>');
    expect(home).toContain('<span class="meta">9×9 · Relationship checks</span>');
    expect(home).toContain("<summary>Difficulty ratings</summary>");
    expect(home).toMatch(/<section class="family" id="family-[a-z0-9-]+">/);
    expect(home).toContain("hardest deduction this solver needed");
    expect(home).toContain('<meta property="og:url" content="https://operdeck.github.io/human-reasoning-puzzles/" />');
    expect(home).toContain('<meta name="robots" content="index,follow,max-image-preview:large" />');
    expect(home).toContain(
      '<meta property="og:image" content="https://operdeck.github.io/human-reasoning-puzzles/icon-512.png" />',
    );
    expect(home).toContain('"@type":"WebSite"');
    expect(home).toContain('"@type":"WebApplication"');
    expect(home).toContain('"applicationCategory":"GameApplication"');
  });

  it("adds the installable-app head tags to every page, with absolute paths", () => {
    const files = render();
    for (const file of ["index.html", "murdoku/index.html", "p/first-case/index.html"]) {
      const page = pageFor(files, file);
      expect(page).toContain(
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />',
      );
      expect(page).toContain('<link rel="manifest" href="/human-reasoning-puzzles/manifest.json" />');
      expect(page).toContain(
        '<link rel="apple-touch-icon" sizes="180x180" href="/human-reasoning-puzzles/apple-touch-icon.png" />',
      );
      expect(page).toContain('<meta name="apple-mobile-web-app-capable" content="yes" />');
      expect(page).toContain(`<meta name="apple-mobile-web-app-title" content="${APP_SHORT_NAME}" />`);
      expect(page).toContain('<meta name="apple-mobile-web-app-status-bar-style" content="default" />');
      expect(page).toContain('<meta name="theme-color" content="#ffffff" />');
      expect(page).toContain(
        'navigator.serviceWorker.register("/human-reasoning-puzzles/sw.js").catch(() => {});',
      );
    }
  });

  it("gives the home page a base so the offline shell keeps its relative assets", () => {
    const home = pageFor(render(), "index.html");
    expect(home).toContain('<base href="/human-reasoning-puzzles/" />');
  });

  it("writes a manifest whose start, scope and icons follow SITE_URL", () => {
    const manifest = JSON.parse(pageFor(render(), "manifest.json"));
    expect(manifest).toMatchObject({
      name: APP_NAME,
      short_name: APP_SHORT_NAME,
      start_url: "/human-reasoning-puzzles/",
      scope: "/human-reasoning-puzzles/",
      display: "standalone",
      background_color: "#ffffff",
      theme_color: "#ffffff",
    });
    expect(manifest.icons).toEqual([
      { src: "/human-reasoning-puzzles/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/human-reasoning-puzzles/icon-512.png", sizes: "512x512", type: "image/png" },
    ]);
    const preview = JSON.parse(pageFor(render("https://example.test/preview/"), "manifest.json"));
    expect(preview.start_url).toBe("/preview/");
    expect(preview.scope).toBe("/preview/");
    expect(preview.icons[0].src).toBe("/preview/icon-192.png");
    expect(rootPath("https://example.test")).toBe("/");
    expect(rootPath("https://example.test/human-reasoning-puzzles/")).toBe("/human-reasoning-puzzles/");
    expect(appManifest().name).toBe(APP_NAME);
  });

  it("keeps an unknown grade visible and flags it in the static list", () => {
    const odd = { ...murdoku, id: "odd", grade: "mystery" };
    const files = renderPages({
      index: { license: "All rights reserved.", puzzles: [odd] },
      built: shell,
      site: DEFAULT_SITE,
      lastmod: TODAY,
    });
    expect(pageFor(files, "index.html")).toContain(
      '<span class="meta" title="This solver grade has no player-facing name yet.">4×4 · mystery</span>',
    );
    expect(pageFor(files, "p/odd/index.html")).toContain("Murdoku · Demo · 4×4 · mystery</p>");
  });

  it("lists only Murdoku cases on the Murdoku landing page", () => {
    const landing = pageFor(render(), "murdoku/index.html");
    expect(landing).toContain(`Play free Murdoku online: 1 original murder-mystery logic puzzle`);
    expect(landing).toContain('<a href="../p/first-case/">The first case</a>');
    expect(landing).not.toContain("sudoku_1");
  });

  it("loads the player on each puzzle page and keeps a static fallback", () => {
    const page = pageFor(render(), "p/first-case/index.html");
    expect(page).toContain("<title>The first case – Murdoku murder mystery (4×4) | Human reasoning puzzles</title>");
    expect(page).toContain('<link rel="canonical" href="https://operdeck.github.io/human-reasoning-puzzles/p/first-case/" />');
    expect(page).toContain('<meta name="description" content="Play &quot;The first case&quot; online');
    expect(page).toContain("(difficulty: Forced moves)");
    expect(page).toContain("<p>Murdoku · Demo · 4×4 · Forced moves</p>");
    expect(page).toContain('<meta property="og:url" content="https://operdeck.github.io/human-reasoning-puzzles/p/first-case/" />');
    // Social platforms ignore an SVG og:image; the app icon is the PNG fallback.
    expect(page).toContain(
      '<meta property="og:image" content="https://operdeck.github.io/human-reasoning-puzzles/icon-512.png" />',
    );
    expect(page).toContain(
      '<meta property="og:image:alt" content="The first case, Murdoku murder mystery" />',
    );
    expect(page).toContain('<meta name="twitter:card" content="summary" />');
    const jsonLd = page.match(/<script type="application\/ld\+json">([^<]+)<\/script>/)?.[1];
    expect(jsonLd).toBeDefined();
    const graph = JSON.parse(jsonLd!)["@graph"];
    expect(graph[0]).toMatchObject({
      "@type": "WebPage",
      name: "The first case",
      url: `${DEFAULT_SITE}/p/first-case/`,
      isAccessibleForFree: true,
      primaryImageOfPage: {
        "@type": "ImageObject",
        url: `${DEFAULT_SITE}/puzzles/first-case.svg`,
      },
    });
    expect(graph[1]).toMatchObject({
      "@type": "BreadcrumbList",
      itemListElement: [
        { position: 1, name: "All puzzles", item: `${DEFAULT_SITE}/` },
        { position: 2, name: "Murdoku", item: `${DEFAULT_SITE}/murdoku/` },
        { position: 3, name: "The first case", item: `${DEFAULT_SITE}/p/first-case/` },
      ],
    });
    expect(page).toContain('<base href="../../" />');
    expect(page).toContain('<a href="./">← All puzzles</a>');
    expect(page).toContain('src="./assets/index-abc.js"');
    expect(page).toContain('href="./assets/index-abc.css"');
    expect(page).toContain('<main id="app" data-puzzle-id="first-case">');
    expect(page).toContain('<img src="puzzles/first-case.svg"');
    expect(page).toContain('<a class="cta" href="./#first-case">Play this puzzle</a>');
    expect(page).toContain("<noscript><style>");
    expect(page).toContain(`<a href="${REPO}">human reasoning puzzles</a>`);
  });

  it("uses a section's PNG card as the social preview", () => {
    const files = renderPages({
      index: { ...index, puzzles: [{ ...sudoku, preview: "sudoku-card.png" }] },
      built: shell,
    });
    const page = pageFor(files, "p/sudoku_1/index.html");
    expect(page).toContain(
      '<meta property="og:image" content="https://operdeck.github.io/human-reasoning-puzzles/puzzles/sudoku-card.png" />',
    );
    expect(page).toContain(
      '<meta property="og:image:alt" content="Sudoku 1 &amp; friends, Sudoku puzzle" />',
    );
    // The exact puzzle stays available to search engines as an image.
    expect(page).toContain(
      '"primaryImageOfPage":{"@type":"ImageObject","url":"https://operdeck.github.io/human-reasoning-puzzles/puzzles/sudoku_1.svg"}',
    );
  });

  it("links each puzzle page to its neighbours, and gives a removed puzzle a home", () => {
    const files = render();
    const first = pageFor(files, "p/first-case/index.html");
    expect(first).toContain('<a href="p/sudoku_1/">Next: Sudoku 1 &amp; friends</a>');
    expect(first).not.toContain("← Previous:");
    const last = pageFor(files, "p/sudoku_1/index.html");
    expect(last).toContain('<a href="p/first-case/">← Previous: The first case</a>');
    expect(last).not.toContain("Next:");
    const missing = pageFor(files, "404.html");
    expect(missing).toContain('<meta name="robots" content="noindex,follow" />');
    expect(missing).toContain('<base href="/human-reasoning-puzzles/" />');
    expect(missing).toContain('<a href="./">full collection of free logic puzzles</a>');
  });

  it("states each section's family rules once, under its puzzles", () => {
    const files = renderPages({
      index: { ...index, puzzles: [murdoku, { ...murdoku, id: "second-case" }, sudoku] },
      built: shell,
    });
    const home = pageFor(files, "index.html");
    expect(home.match(/class="family-rules"/g)).toHaveLength(2);
    expect(home.match(/<h3>How to play<\/h3>/g)).toHaveLength(2);
    expect(home).toContain(
      "<li>Place every suspect so nobody shares a row or column &amp; keep to the clues.</li>",
    );
    expect(home).toContain(
      "<li>Fill the grid so every row, column and box contains each digit once.</li>",
    );
    // The landing page for Murdoku carries the rules of each series it lists.
    expect(pageFor(files, "murdoku/index.html").match(/class="family-rules"/g)).toHaveLength(1);
    // A puzzle page speaks for one puzzle, never for the family.
    expect(pageFor(files, "p/sudoku_1/index.html")).not.toContain('class="family-rules"');
  });

  it("caveats a section whose puzzles have no browser player yet", () => {
    const unplayable = {
      ...sudoku,
      id: "constellation_1",
      title: "Constellation",
      family: "constellation",
      familyLabel: "Constellation",
      section: "Constellation",
      playable: false,
      unsupported: "This family has no browser player yet.",
      rules: ["Join every star so each line crosses exactly one other."],
    };
    const files = renderPages({ index: { ...index, puzzles: [unplayable] }, built: shell });
    const home = pageFor(files, "index.html");
    expect(home).toContain(
      '<p class="family-caveat"><strong>Not playable online yet.</strong> ' +
        "This family has no browser player yet.</p>",
    );
    expect(home).toContain("<h3>How to play</h3>");
    // A section with one playable puzzle speaks through that puzzle's badge instead.
    const mixed = renderPages({
      index: { ...index, puzzles: [{ ...unplayable, playable: true }] },
      built: shell,
    });
    expect(pageFor(mixed, "index.html")).not.toContain('class="family-caveat"');
  });

  it("leaves a section without rules unadorned", () => {
    const { rules: _rules, ...bare } = sudoku;
    const files = renderPages({ index: { ...index, puzzles: [bare] }, built: shell });
    expect(pageFor(files, "index.html")).not.toContain('class="family-rules"');
  });

  it("keeps one illustrated preview per section on both landing pages", () => {
    const files = renderPages({
      index: {
        ...index,
        puzzles: [murdoku, { ...murdoku, id: "second-case" }, { ...sudoku, preview: "sudoku-card.png" }],
      },
      built: shell,
    });
    const home = pageFor(files, "index.html");
    expect(home.match(/class="family-thumbnail"/g)).toHaveLength(2);
    expect(home).toContain('src="puzzles/first-case.svg"');
    expect(home).not.toContain('src="puzzles/second-case.svg"');
    expect(home).toContain('src="puzzles/sudoku-card.png"');
    expect(home).not.toContain('src="puzzles/sudoku_1.svg"');
    const landing = pageFor(files, "murdoku/index.html");
    expect(landing.match(/class="family-thumbnail"/g)).toHaveLength(1);
    expect(landing).toContain('src="../puzzles/first-case.svg"');
  });

  it("credits Murdoku's inventor wherever a Murdoku appears, and nowhere else", () => {
    const files = render();
    expect(MURDOKU_CREDIT).toBe(
      'Murdoku was invented by <a href="https://murdoku.com" ' +
      'title="Murdoku books and free puzzles by their inventor">Manuel Garand</a>.',
    );
    for (const file of ["index.html", "murdoku/index.html", "p/first-case/index.html"]) {
      expect(pageFor(files, file)).toContain(`<p class="credit">${MURDOKU_CREDIT}</p>`);
    }
    // The home page carries it inside the Murdoku section, not in its header.
    const home = pageFor(files, "index.html");
    expect(home).not.toContain(`</p>\n      <p class="credit">`);
    expect(home).toContain(`<div class="family-rules"><h3>How to play</h3><ul><li>Place`);
    expect(home).toContain(`</ul><p class="credit">${MURDOKU_CREDIT}</p></div>`);
    expect(pageFor(files, "p/sudoku_1/index.html")).not.toContain("Manuel Garand");
  });

  it("escapes titles in HTML but still links them into the player", () => {
    const page = pageFor(render(), "p/sudoku_1/index.html");
    expect(page).toContain("<h1>Sudoku 1 &amp; friends</h1>");
    expect(page).toContain('alt="Sudoku 1 &amp; friends, Sudoku puzzle"');
  });

  it("lists the home page, the Murdoku page and every puzzle once in the sitemap", () => {
    const sitemap = pageFor(render(), "sitemap.xml");
    const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1]);
    expect(urls).toEqual([
      `${DEFAULT_SITE}/`,
      `${DEFAULT_SITE}/murdoku/`,
      `${DEFAULT_SITE}/p/first-case/`,
      `${DEFAULT_SITE}/p/sudoku_1/`,
    ]);
    expect(pageFor(render(), "robots.txt")).toContain(`Sitemap: ${DEFAULT_SITE}/sitemap.xml`);
  });

  it("dates every sitemap entry, and lets a puzzle date itself", () => {
    const dates = pageFor(render(), "sitemap.xml").match(/<lastmod>[^<]+<\/lastmod>/g);
    expect(dates).toEqual(Array(4).fill(`<lastmod>${TODAY}</lastmod>`));
    const dated = renderPages({
      index: { ...index, puzzles: [{ ...murdoku, updated: "2025-01-02" }, sudoku] },
      built: shell,
      site: DEFAULT_SITE,
      lastmod: TODAY,
    });
    expect(pageFor(dated, "sitemap.xml")).toContain(
      `<url><loc>${DEFAULT_SITE}/p/first-case/</loc><lastmod>2025-01-02</lastmod></url>`,
    );
  });

  it("follows SITE_URL for previews on another host", () => {
    const files = render("https://example.test/preview/");
    expect(pageFor(files, "index.html")).toContain('<link rel="canonical" href="https://example.test/preview/" />');
    expect(pageFor(files, "sitemap.xml")).toContain("<loc>https://example.test/preview/p/sudoku_1/</loc>");
  });

  it("names the site in the home page title and the Murdoku page in its own", () => {
    const files = render();
    expect(pageFor(files, "index.html")).toContain(SITE_NAME);
    expect(pageFor(files, "murdoku/index.html")).toContain(
      `<title>Murdoku online – free murder mystery logic puzzles | ${SITE_NAME}</title>`,
    );
  });
});

describe("analytics", () => {
  const endpoint = "https://demo.goatcounter.com/count";

  it("stays silent unless ANALYTICS_URL is set", () => {
    for (const file of render()) {
      expect(file.contents).not.toContain("goatcounter");
    }
    expect(analyticsTags("")).toBe("");
    expect(analyticsTags(undefined)).toBe("");
  });

  it("counts each app route itself, and lets static pages count on load", () => {
    const files = renderPages({ index, built: shell, analytics: endpoint });
    const home = pageFor(files, "index.html");
    const puzzle = pageFor(files, "p/first-case/index.html");
    const landing = pageFor(files, "murdoku/index.html");
    const script = `<script data-goatcounter="${endpoint}" async src="https://gc.zgo.at/count.js"></script>`;
    for (const page of [home, puzzle, landing]) expect(page).toContain(script);
    // The app counts its own route, so count.js must not count the canonical URL too.
    expect(home).toContain("window.goatcounter = { no_onload: true };");
    expect(puzzle).toContain("window.goatcounter = { no_onload: true };");
    expect(landing).not.toContain("no_onload");
  });

  it("refuses an endpoint that is not plain https", () => {
    for (const bad of [
      "not a url",
      "http://demo.goatcounter.com/count",
      "https://user:pass@demo.goatcounter.com/count",
      "https://demo.goatcounter.com/count\nUser-agent: *",
    ]) {
      expect(() => renderPages({ index, built: shell, analytics: bad })).toThrow(/ANALYTICS_URL/);
    }
    expect(analyticsAddress(endpoint)).toBe(endpoint);
  });
});

describe("hostile input", () => {
  it("refuses puzzle ids that could leave the dist directory", () => {
    for (const id of ["../../escaped", "a/b", "..", ".", "", "a\\b", null, 42]) {
      expect(() =>
        renderPages({
          index: { puzzles: [{ ...murdoku, id }] },
          built: shell,
          site: DEFAULT_SITE,
          lastmod: TODAY,
        }),
      ).toThrow(/unsafe puzzle id/);
    }
    expect(puzzleId({ id: "murdoku_1_first_case" }, 0)).toBe("murdoku_1_first_case");
    expect(puzzleId({ id: "food-murdoku-2" }, 3)).toBe("food-murdoku-2");
  });

  it("writes nothing outside the directory being built", async () => {
    const root = await mkdtemp(path.join(tmpdir(), "prerender-hostile-"));
    const dist = path.join(root, "dist");
    await mkdir(path.join(dist, "puzzles"), { recursive: true });
    await writeFile(path.join(dist, "index.html"), shell);
    await writeFile(
      path.join(dist, "puzzles", "index.json"),
      JSON.stringify({ puzzles: [{ ...murdoku, id: "../../escaped" }] }),
    );
    await expect(prerender({ distDir: dist })).rejects.toThrow(/unsafe puzzle id/);
    expect(existsSync(path.join(root, "escaped"))).toBe(false);
    await rm(root, { recursive: true, force: true });
  });

  it("refuses a SITE_URL that is not a plain http(s) origin", () => {
    for (const site of ["not a url", "javascript:alert(1)", "file:///etc/passwd",
      "https://user:pass@example.test", "data:text/html,<script>"]) {
      expect(() =>
        renderPages({ index, built: shell, site, lastmod: TODAY }),
      ).toThrow(/SITE_URL/);
    }
    expect(siteAddress("https://example.test/preview/")).toBe("https://example.test/preview");
    expect(siteAddress("https://example.test/preview///?x=1#y")).toBe("https://example.test/preview");
  });

  it("refuses a SITE_URL that carries whitespace or control characters", () => {
    for (const site of ["https://evil.test/\nUser-agent: *\nDisallow: /", "https://evil.test/ ", "https://evil.test/\u0000"]) {
      expect(() =>
        renderPages({ index, built: shell, site, lastmod: TODAY }),
      ).toThrow(/whitespace or control characters/);
    }
  });

  it("ignores dates the export cannot promise", () => {
    const files = renderPages({
      index: { puzzles: [{ ...murdoku, updated: "not-a-date</lastmod><x>" }] },
      built: shell,
      site: DEFAULT_SITE,
      lastmod: TODAY,
    });
    expect(pageFor(files, "sitemap.xml")).not.toContain("not-a-date");
    expect(pageFor(files, "sitemap.xml")).toContain(`<lastmod>${TODAY}</lastmod>`);
    expect(sitemapDate("2025-01-02", TODAY)).toBe("2025-01-02");
    expect(sitemapDate(undefined, TODAY)).toBe(TODAY);
  });

  it("escapes a hostile title out of the HTML and the JSON-LD block", () => {
    const files = renderPages({
      index: { puzzles: [{ ...sudoku, id: "ok", title: '</script><script>alert(1)</script>' }] },
      built: shell,
      site: DEFAULT_SITE,
      lastmod: TODAY,
    });
    const page = pageFor(files, "p/ok/index.html");
    expect(page).not.toContain("<script>alert");
    expect(page.match(/<script/g)).toHaveLength(3); // metadata, service-worker registration and the built player
    expect(page).toContain("&lt;/script&gt;");
    expect(page).toContain("\\u003c/script>");
  });

  it("fails loudly on an index without puzzles instead of writing junk", () => {
    for (const bad of [{}, { puzzles: "nope" }, null]) {
      expect(() =>
        renderPages({ index: bad as never, built: shell, site: DEFAULT_SITE, lastmod: TODAY }),
      ).toThrow(/no puzzles array/);
    }
  });
});

describe("verificationTags", () => {
  it("carries a Google or Bing verification tag from the built shell into every page", () => {
    const tagged = shell.replace(
      "<title>",
      '<meta name="google-site-verification" content="TEST" />\n    <title>',
    );
    expect(verificationTags(tagged)).toHaveLength(1);
    expect(verificationTags(shell)).toHaveLength(0);
    for (const file of render(DEFAULT_SITE, tagged).filter((page) => page.path.endsWith(".html"))) {
      expect(file.contents).toContain('<meta name="google-site-verification" content="TEST" />');
    }
  });
});

describe("prerender", () => {
  it("writes the pages next to the built app and reports the puzzle count", async () => {
    const dist = await mkdtemp(path.join(tmpdir(), "prerender-"));
    await mkdir(path.join(dist, "puzzles"), { recursive: true });
    await writeFile(path.join(dist, "index.html"), shell);
    await writeFile(path.join(dist, "puzzles", "index.json"), JSON.stringify(index));
    const { puzzles, files } = await prerender({ distDir: dist });
    expect(puzzles).toBe(2);
    expect(files).toHaveLength(9);
    expect(await readFile(path.join(dist, "p", "first-case", "index.html"), "utf8")).toContain(
      "The first case",
    );
    expect(await readFile(path.join(dist, "robots.txt"), "utf8")).toContain("Sitemap:");
    expect(JSON.parse(await readFile(path.join(dist, "manifest.json"), "utf8")).start_url).toBe(
      "/human-reasoning-puzzles/",
    );
    const worker = await readFile(path.join(dist, "sw.js"), "utf8");
    expect(worker).toContain('const ROOT = "/human-reasoning-puzzles/";');
    expect(worker).toContain('"/human-reasoning-puzzles/puzzles/index.json"');
    expect(files.map((file) => file.path)).toContain("sw.js");
    await rm(dist, { recursive: true, force: true });
  });
});

describe("app icons", () => {
  it("ships square, opaque PNGs for the home screen", async () => {
    const icons = [
      ["apple-touch-icon.png", 180],
      ["icon-192.png", 192],
      ["icon-512.png", 512],
    ] as const;
    for (const [name, size] of icons) {
      const bytes = new Uint8Array(await readFile(new URL(`../public/${name}`, import.meta.url)));
      expect([...bytes.slice(0, 8)]).toEqual([137, 80, 78, 71, 13, 10, 26, 10]);
      const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
      expect(view.getUint32(16)).toBe(size);
      expect(view.getUint32(20)).toBe(size);
      // Colour type 4 and 6 carry an alpha channel; iOS paints transparency black.
      expect([4, 6]).not.toContain(view.getUint8(25));
    }
  });
});

describe("service worker", () => {
  it("precaches the shell and every bundle, keyed by a content version", async () => {
    const dist = await mkdtemp(path.join(tmpdir(), "prerender-sw-"));
    for (const dir of ["puzzles", "assets", "murdoku", path.join("p", "first-case")]) {
      await mkdir(path.join(dist, dir), { recursive: true });
    }
    await writeFile(path.join(dist, "index.html"), "shell");
    await writeFile(path.join(dist, "murdoku", "index.html"), "landing");
    await writeFile(path.join(dist, "p", "first-case", "index.html"), "page");
    await writeFile(path.join(dist, "puzzles", "index.json"), "{}");
    await writeFile(path.join(dist, "puzzles", "first-case.svg"), "<svg/>");
    await writeFile(path.join(dist, "assets", "app.js"), "js");
    await writeFile(path.join(dist, "manifest.json"), "{}");
    await writeFile(path.join(dist, "sw.js"), "old");
    await writeFile(path.join(dist, "sitemap.xml"), "");
    await writeFile(path.join(dist, "robots.txt"), "");
    const entries = await precacheEntries("/human-reasoning-puzzles/", dist);
    expect(entries.map((entry) => entry.url)).toEqual([
      "/human-reasoning-puzzles/assets/app.js",
      "/human-reasoning-puzzles/",
      "/human-reasoning-puzzles/manifest.json",
      "/human-reasoning-puzzles/murdoku/",
      "/human-reasoning-puzzles/puzzles/first-case.svg",
      "/human-reasoning-puzzles/puzzles/index.json",
    ]);
    const worker = serviceWorker({
      root: "/human-reasoning-puzzles/",
      version: "abc123",
      precache: entries.map((entry) => entry.url),
    });
    expect(worker).toContain('const ROOT = "/human-reasoning-puzzles/";');
    expect(worker).toContain('const CACHE = "hrp-abc123";');
    expect(worker).toContain('caches.match(ROOT)');
    expect(worker).toContain('"/human-reasoning-puzzles/puzzles/index.json"');
    expect(worker).not.toContain("p/first-case/index.html");
    await rm(dist, { recursive: true, force: true });
  });
});

describe("buildDate", () => {
  it("uses today in UTC, or SOURCE_DATE_EPOCH for a reproducible build", () => {
    expect(buildDate(new Date("2026-11-08T23:30:00Z"))).toBe("2026-11-08");
    const saved = process.env.SOURCE_DATE_EPOCH;
    process.env.SOURCE_DATE_EPOCH = "1700000000";
    try {
      expect(buildDate(new Date("2026-11-08T23:30:00Z"))).toBe("2023-11-14");
    } finally {
      if (saved === undefined) delete process.env.SOURCE_DATE_EPOCH;
      else process.env.SOURCE_DATE_EPOCH = saved;
    }
  });
});
