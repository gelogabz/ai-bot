// Render a terminal session as a dark "console" PNG, for the README.
//
//   NODE_PATH=<playwright-node_modules> node tools/render_terminal.cjs \
//       <output-text-file> <out.png> "<command shown in the title bar>"
const { chromium } = require("playwright");
const fs = require("fs");

const [, , textPath, outPath, command] = process.argv;
if (!textPath || !outPath) {
  console.error("usage: render_terminal.cjs <text-file> <out.png> [command]");
  process.exit(1);
}

const escape = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const text = fs.readFileSync(textPath, "utf8").replace(/\s+$/, "");
const lines = text.split("\n").map((line) => {
  let cls = "";
  if (/BAYAN/.test(line)) cls = "brand";
  else if (/^\s{2}(Answer|Sources|question|provider|retrieved)\b/.test(line)) cls = "label";
  else if (/^\s*\[?\d+\]?\s.*(http|bettergov|\.gov)/.test(line)) cls = "src";
  return `<span class="${cls}">${escape(line) || " "}</span>`;
});

const html = `<!doctype html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
  :root { --ink:#0c1a26; --panel:#0f2233; --text:#e7eef4; --muted:#7f97aa; --gold:#e0a83e; --blue:#66b0e6; }
  body { margin:0; background:var(--ink); padding:40px; font-family:"JetBrains Mono", monospace; }
  .window { max-width:940px; margin:0 auto; background:var(--panel); border:1px solid #1e3a52;
            border-radius:12px; overflow:hidden; box-shadow:0 24px 60px rgba(0,0,0,.45); }
  .bar { display:flex; align-items:center; gap:8px; padding:12px 16px; background:#0b1a26; border-bottom:1px solid #1e3a52; }
  .dot { width:11px; height:11px; border-radius:50%; background:#24435c; }
  .cmd { margin-left:10px; color:var(--muted); font-size:13px; }
  .cmd b { color:var(--text); font-weight:600; }
  pre { margin:0; padding:26px 28px 30px; color:var(--text); font-size:14.5px; line-height:1.5; white-space:pre; }
  .brand { color:var(--gold); font-weight:600; }
  .label { color:var(--blue); font-weight:600; }
  .src { color:var(--muted); }
</style></head><body>
  <div class="window">
    <div class="bar"><span class="dot"></span><span class="dot"></span><span class="dot"></span>
      <span class="cmd"><b>$</b> ${escape(command || "bayan")}</span></div>
    <pre>${lines.join("\n")}</pre>
  </div>
</body></html>`;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2 });
  await page.setContent(html, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  const el = await page.$(".window");
  await el.screenshot({ path: outPath });
  console.log("saved", outPath);
  await browser.close();
})();
