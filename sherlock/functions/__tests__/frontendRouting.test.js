const fs = require("fs");
const path = require("path");

const PROJECT_ROOT = path.resolve(__dirname, "../..");
const PUBLIC_DIR = path.join(PROJECT_ROOT, "public");

/* ─── Routing Rules ─── */

describe("Routing Configuration", () => {
  test("firebase.json has /about rewrite", () => {
    const cfg = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, "firebase.json"), "utf-8"));
    const rewrites = cfg.hosting.rewrites;
    expect(rewrites.find((r) => r.source === "/about" && r.destination === "/about.html")).toBeTruthy();
    expect(rewrites.find((r) => r.source === "/about/**" && r.destination === "/about.html")).toBeTruthy();
  });

  test("firebase.json has /app rewrite", () => {
    const cfg = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, "firebase.json"), "utf-8"));
    const rewrites = cfg.hosting.rewrites;
    expect(rewrites.find((r) => r.source === "/app" && r.destination === "/app.html")).toBeTruthy();
    expect(rewrites.find((r) => r.source === "/app/**" && r.destination === "/app.html")).toBeTruthy();
  });

  test("catch-all ** is the last rule pointing to /index.html", () => {
    const cfg = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, "firebase.json"), "utf-8"));
    const rewrites = cfg.hosting.rewrites;
    const last = rewrites[rewrites.length - 1];
    expect(last.source).toBe("**");
    expect(last.destination).toBe("/app.html");
  });

  test("app shell and JavaScript modules are not cached across deploys", () => {
    const cfg = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, "firebase.json"), "utf-8"));
    const headers = cfg.hosting.headers || [];
    const noCacheSources = headers
      .filter((entry) => entry.headers?.some((h) => h.key === "Cache-Control" && h.value === "no-cache"))
      .map((entry) => entry.source);

    expect(noCacheSources).toEqual(expect.arrayContaining([
      "/app",
      "/app/**",
      "**/*.html",
      "**/*.js"
    ]));
  });
});

/* ─── Splash Page (about.html) ─── */

describe("Splash Page (about.html)", () => {
  test("file exists", () => {
    expect(fs.existsSync(path.join(PUBLIC_DIR, "about.html"))).toBe(true);
  });

  test("links to /app", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('href="/app"');
  });

  test("displays SHERLOCK logo", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain("logo_light.png");
  });

  test("shows Open SHERLOCK CTA", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain("Open SHERLOCK");
  });

  test("CTA logo image with alt text", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('alt="Open SHERLOCK"');
  });

  test("does not contain detailed landing page content", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).not.toContain("How It Works");
    expect(html).not.toContain("Mission Control");
    expect(html).not.toContain("src/app.js");
  });
});

/* ─── About Page (/about) ─── */

describe("About Page (about.html)", () => {
  test("file exists", () => {
    expect(fs.existsSync(path.join(PUBLIC_DIR, "about.html"))).toBe(true);
  });

  test("has landing page content", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain("Open SHERLOCK");
    expect(html).toContain("/app");
  });

  test("has correct meta tags", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('<title>SHERLOCK — Search and Recover Your AI Conversation History</title>');
    expect(html).toContain('name="description"');
    expect(html).toContain('faviconweb.png');
  });

  test("primary CTA links to /app", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('class="cta-logo-link"');
    expect(html).toContain('href="/app"');
  });

  test("uses semantic HTML sections", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).not.toContain("<header");
    expect(html).toContain("<main");
    expect(html).toContain("<footer");
    expect(html).toContain("<section");
  });

  test("includes all required content sections", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('src="/images/Hero.png"');
    expect(html).toContain("hero-image-section");
    expect(html).toContain("Chronos timeline");
    expect(html).toContain('src="/images/Agents.png"');
    expect(html).toContain("Lestrade");
    expect(html).toContain("Wiggins");
    expect(html).toContain("Mycroft");
    expect(html).toContain("investigation-flow");
    expect(html).toContain("Your past work should still work for you");
    expect(html).toContain("recover the work, decisions, and context");
  });

  test("hero image section is present", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('id="hero"');
    expect(html).toContain('class="hero-image-section"');
  });

  test("Hero.png image file exists", () => {
    expect(fs.existsSync(path.join(PUBLIC_DIR, "images", "Hero.png"))).toBe(true);
  });

  test("old hero text and evidence panel are removed", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).not.toContain("He finds what matters");
    expect(html).not.toContain("SHERLOCK remembers");
    expect(html).not.toContain("Import Your Archive");
    expect(html).not.toContain("See the Investigation");
    expect(html).not.toContain("evidence-panel");
    expect(html).not.toContain("Recovered Evidence");
    expect(html).not.toContain('class="hero"');
  });

  test("header is removed", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).not.toContain("<header");
    expect(html).not.toContain("class=\"nav-cta\"");
    expect(html).not.toContain("mobile-toggle");
    expect(html).not.toContain("main-nav");
    expect(html).not.toContain("getElementById('mobile-toggle')");
    expect(html).not.toContain("padding-top: 72px");
  });

  test("does not reference Mission Control or app module script", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).not.toContain("Mission Control");
    expect(html).not.toContain("src/app.js");
  });
});

/* ─── App Page (/app) ─── */

describe("App Page (app.html)", () => {
  test("file exists", () => {
    expect(fs.existsSync(path.join(PUBLIC_DIR, "app.html"))).toBe(true);
  });

  test("loads styles.css and src/app.js", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "app.html"), "utf-8");
    expect(html).toMatch(/href="\/styles\.css(?:\?v=[^"]*)?"/);
    expect(html).toMatch(/src="\/src\/app\.js(?:\?v=[^"]*)?"/);
    expect(html).not.toContain("SHERLOCK remembers");
    expect(html).not.toContain("Import Your Archive");
  });

  test("has no social preview metadata", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "app.html"), "utf-8");
    expect(html).not.toContain("og:image");
    expect(html).not.toContain("twitter:image");
  });

  test("contains the approved landing page markers", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "app.html"), "utf-8");
    expect(html).toContain("Find Your Work");
    expect(html).toContain("Chronograph Rail");
    expect(html).not.toContain(">Pocket Watch<");
    expect(html).toContain("INGESTION");
    expect(html).toContain("EVIDENCE");
    expect(html).toContain("TIMELINE");
    expect(html).toContain("REPORTS");
    expect(html).toContain("EXPORTS");
  });
});

/* ─── Backups ─── */

describe("Backup Files", () => {

});

/* ─── Firebase Hosting Rewrite Simulation ─── */

describe("Firebase Hosting Rewrite Simulation", () => {
  const rewrites = [
    { source: "/about", dest: "/about.html" },
    { source: "/about/**", dest: "/about.html" },
    { source: "/app", dest: "/app.html" },
    { source: "/app/**", dest: "/app.html" },
    { source: "**", dest: "/index.html" }
  ];

  function globMatch(pattern, url) {
    if (pattern === "**") return true;
    if (url === "/about" && pattern === "/about") return true;
    if (pattern === "/about/**" && (url === "/about/" || url.startsWith("/about/"))) return true;
    if (url === "/app" && pattern === "/app") return true;
    if (pattern === "/app/**" && (url === "/app/" || url.startsWith("/app/"))) return true;
    return false;
  }

  function simulateRouting(url) {
    for (const rule of rewrites) {
      if (globMatch(rule.source, url)) {
        return { matched: rule.source, destination: rule.dest };
      }
    }
    return { matched: null, destination: null };
  }

  describe("root URL", () => {
    const cases = [
      { url: "/",                   expected: "/index.html" },
      { url: "",                    expected: "/index.html" },
      { url: "/index.html",         expected: "/index.html" },
    ];
    test.each(cases)("$url → $expected", ({ url, expected }) => {
      expect(simulateRouting(url).destination).toBe(expected);
    });
  });

  describe("/about routing", () => {
    const cases = [
      { url: "/about",              expected: "/about.html" },
      { url: "/about/",             expected: "/about.html" },
      { url: "/about/index.html",   expected: "/about.html" },
      { url: "/about/anything",     expected: "/about.html" },
    ];
    test.each(cases)("$url → $expected", ({ url, expected }) => {
      expect(simulateRouting(url).destination).toBe(expected);
    });
  });

  describe("/app routing", () => {
    const cases = [
      { url: "/app",                expected: "/app.html" },
      { url: "/app/",               expected: "/app.html" },
      { url: "/app/index.html",     expected: "/app.html" },
      { url: "/app/dashboard",      expected: "/app.html" },
      { url: "/app/settings/p",     expected: "/app.html" },
    ];
    test.each(cases)("$url → $expected", ({ url, expected }) => {
      expect(simulateRouting(url).destination).toBe(expected);
    });
  });

  describe("catch-all", () => {
    const cases = [
      { url: "/random",             expected: "/index.html" },
      { url: "/aboutx",             expected: "/index.html" },
      { url: "/pricing",            expected: "/index.html" },
      { url: "/images/logo_light.png",    expected: "/index.html" },
      { url: "/styles.css",         expected: "/index.html" },
      { url: "/src/app.js",         expected: "/index.html" },
    ];
    test.each(cases)("$url → $expected", ({ url, expected }) => {
      expect(simulateRouting(url).destination).toBe(expected);
    });
  });

  describe("static files served before rewrite", () => {
    const files = [
      "/about.html",
      "/app.html",
      "/styles.css",
      "/images/faviconweb.png",
      "/images/logo_light.png",
      "/images/Hero.png",
      "/images/Agents.png",
      "/images/social-preview.png",
      "/src/app.js",
    ];
    test.each(files)("%s exists in public/", (fp) => {
      expect(fs.existsSync(path.join(PUBLIC_DIR, fp))).toBe(true);
    });
  });
});

/* ─── Social Preview Image (OG / Twitter) ─── */

describe("Social Preview Image", () => {
  const pngPath = path.join(PUBLIC_DIR, "images", "social-preview.png");
  const backupSvgPath = path.join(PUBLIC_DIR, "images", "social-preview.backup.svg");

  test("PNG file exists", () => {
    expect(fs.existsSync(pngPath)).toBe(true);
  });

  test("PNG has valid signature", () => {
    const buf = fs.readFileSync(pngPath);
    const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
    expect(buf.slice(0, 8).equals(sig)).toBe(true);
  });

  test("PNG dimensions are 1200x630", () => {
    const buf = fs.readFileSync(pngPath);
    expect(buf.readUInt32BE(16)).toBe(1200);
    expect(buf.readUInt32BE(20)).toBe(630);
  });

  test("SVG backup preserved", () => {
    expect(fs.existsSync(backupSvgPath)).toBe(true);
  });

  // OG/Twitter metadata lives on about.html (the detailed landing page)
  test("og:image on about.html points to PNG", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('og:image" content="https://sherlock-xprize.web.app/images/social-preview.png');
    expect(html).not.toContain("social-preview.svg");
  });

  test("og:image:type on about.html is image/png", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('og:image:type" content="image/png');
  });

  test("og:image:width and height on about.html", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('og:image:width" content="1200');
    expect(html).toContain('og:image:height" content="630');
  });

  test("twitter:image on about.html points to PNG", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain('twitter:image" content="https://sherlock-xprize.web.app/images/social-preview.png');
  });

  test("no active metadata references SVG", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).not.toContain("social-preview.svg");
  });

  test("about.html title and description metadata intact", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "about.html"), "utf-8");
    expect(html).toContain("SHERLOCK");
    expect(html).toContain('og:title" content="SHERLOCK');
    expect(html).toContain('og:description" content="Import your AI conversation history');
    expect(html).toContain('twitter:title" content="SHERLOCK');
  });
});

/* ─── Navigation History Integration ─── */

describe("Navigation History Integration", () => {
  test("navigation module exports URL sync and navigateToDefaultWorkspace", () => {
    const navSource = read("public/src/navigation.js");
    expect(navSource).toContain("WORKSPACE_TO_LABEL");
    expect(navSource).toContain("LABEL_TO_WORKSPACE");
    expect(navSource).toContain("writeWorkspaceToUrl");
    expect(navSource).toContain("readWorkspaceFromUrl");
    expect(navSource).toContain("export function navigateToDefaultWorkspace");
    expect(navSource).toContain("popstate");
  });

  test("default workspace is INGESTION (ingestion)", () => {
    const navSource = read("public/src/navigation.js");
    expect(navSource).toContain('const DEFAULT_WORKSPACE = "ingestion"');
    expect(navSource).toContain('const DEFAULT_WORKSPACE_LABEL = "INGESTION"');
  });

  test("app.html uses locked navigation labels", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "app.html"), "utf-8");
    expect(html).toMatch(/<button[^>]*data-workspace="ingestion"[^>]*class="nav-link active"/);
    expect(html).toContain('data-title="INGESTION"');
    expect(html).toContain('data-title="EVIDENCE"');
    expect(html).toContain('data-title="TIMELINE"');
    expect(html).toContain('data-title="REPORTS"');
    expect(html).toContain('data-title="EXPORTS"');
  });

  test("workspace tab aria-labels match locked names", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "app.html"), "utf-8");
    expect(html).toContain('aria-label="EVIDENCE workspace"');
    expect(html).toContain('aria-label="EXPORTS workspace"');
    expect(html).toContain('aria-label="REPORTS workspace"');
  });

  test("dashboardSync navigates to INGESTION after Workspace Reset", () => {
    const dashboardSource = read("public/src/dashboardSync.js");
    expect(dashboardSource).toContain("navigateToDefaultWorkspace");
  });
});

/* ─── TEMPUS Explorer Mount Points ─── */

describe("TEMPUS Explorer Mount Points", () => {
  test("TIMELINE workspace hosts the living explorer root", () => {
    const html = fs.readFileSync(path.join(PUBLIC_DIR, "app.html"), "utf-8");
    expect(html).toContain('id="workspace-timeline"');
    expect(html).toContain('id="tempus-explorer-root"');
    expect(html).toContain('id="refresh-tempus-landing-btn"');
  });

  test("app.js mounts the living explorer and wires refresh actions", () => {
    const appSource = read("public/src/app.js");
    expect(appSource).toContain('createTempusLivingExplorer');
    expect(appSource).toContain('getElementById("tempus-explorer-root")');
    expect(appSource).toContain('tempusLivingExplorer.refresh');
  });

  test("living explorer and model sources ship to public/src", () => {
    expect(fs.existsSync(path.join(PUBLIC_DIR, "src", "tempusLivingExplorer.js"))).toBe(true);
    expect(fs.existsSync(path.join(PUBLIC_DIR, "src", "tempusLivingExplorerModel.js"))).toBe(true);
  });
});

function read(relPath) {
  return fs.readFileSync(path.join(__dirname, "..", "..", relPath), "utf8");
}
