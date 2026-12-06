// Render bettergov.ph guide pages to text for the corpus.
//
//   NODE_PATH=<playwright-node_modules> node tools/render_guides.cjs \
//       data/guides.txt data/guides.json
//
// The site is a client-rendered React app, so a plain fetch returns an empty
// shell. We render each guide in a headless browser and keep the <main> text.
const { chromium } = require("playwright");
const fs = require("fs");

const [, , listPath, outPath] = process.argv;
if (!listPath || !outPath) {
  console.error("usage: render_guides.cjs <url-list-file> <out.json>");
  process.exit(1);
}

const urls = fs.readFileSync(listPath, "utf8").split("\n").map((s) => s.trim()).filter(Boolean);

const clean = (text) =>
  text
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .replace(/□/g, "-")
    .trim();

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  const docs = [];

  for (const url of urls) {
    try {
      await page.goto(url, { waitUntil: "networkidle", timeout: 45000 });
      await page.waitForTimeout(1500);
      const title = await page.title();
      const heading = await page.evaluate(() => document.querySelector("h1")?.innerText || "");
      const main = await page.evaluate(() => {
        const node = document.querySelector("main") || document.querySelector("article") || document.body;
        return node.innerText;
      });
      const slug = url.replace(/\/$/, "").split("/").pop();
      docs.push({ url, slug, title: heading || title, text: clean(main) });
      console.log(`ok  ${url}  (${main.length} chars)`);
    } catch (error) {
      console.log(`skip ${url}: ${error.message}`);
    }
  }

  fs.writeFileSync(outPath, JSON.stringify(docs, null, 1));
  console.log(`\nwrote ${docs.length} guides to ${outPath}`);
  await browser.close();
})();
