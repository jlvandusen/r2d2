// Build docs/build_guide.docx from docs/BUILD_GUIDE.md + BOM.md (the Markdown is the source; rerun after editing it).
//
//   cd motor_drives\tools && npm install docx@9 && node make_docx.js
//
// Handles the Markdown these two files use: headings, paragraphs, bullet and numbered lists (nested), tables (with
// images in cells), images, code blocks, **bold**, *italic*, `code` and links. Mermaid blocks become a pointer to the
// HTML guide, which draws the wiring diagram.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, ImageRun, ExternalHyperlink, LevelFormat, BorderStyle, Footer, PageNumber, PageBreak,
} = require("docx");

const ROOT = path.resolve(__dirname, "..");
const OUT = path.join(ROOT, "docs", "build_guide.docx");
const CONTENT_W = 9360;                 // US Letter, 1 in margins (DXA)
const FONT = "Arial";
const BLUE = "1F56B8";

// ---------- inline: **bold**, *italic*, `code`, [text](url), ![img] handled at block level
function inline(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|\*[^*\s][^*]*\*)/g;
  let last = 0, m;
  const push = (t, o = {}) => { if (t) out.push(new TextRun({ text: t, font: FONT, ...base, ...o })); };
  while ((m = re.exec(text))) {
    push(text.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith("**")) out.push(...inline(tok.slice(2, -2), { ...base, bold: true }));
    else if (tok.startsWith("`")) push(tok.slice(1, -1), { font: "Consolas", color: "333333" });
    else if (tok.startsWith("[")) {
      const lm = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(tok);
      if (/^https?:/.test(lm[2])) {
        out.push(new ExternalHyperlink({ link: lm[2], children: [new TextRun({ text: lm[1], font: FONT, ...base, color: BLUE, underline: {} })] }));
      } else out.push(...inline(lm[1], base));             // in-document or repo-relative link: keep the words
    } else push(tok.slice(1, -1), { italics: true });
    last = m.index + tok.length;
  }
  push(text.slice(last));
  return out;
}

// ---------- images
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function image(src, mdDir, maxPx) {
  const file = path.resolve(mdDir, src);
  if (!fs.existsSync(file) || !/\.png$/i.test(file)) return null;
  const { w, h } = pngSize(file);
  const width = Math.min(maxPx, w);
  return new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width, height: Math.round(h * width / w) } });
}

// ---------- tables
function table(rows, mdDir) {
  const cells = rows.map(r => r.replace(/^\||\|$/g, "").split("|").map(c => c.trim()));
  const head = cells[0], body = cells.slice(2);
  const n = head.length;
  const len = i => Math.max(...cells.filter((_, k) => k !== 1).map(r => Math.min((r[i] || "").replace(/!\[[^\]]*\]\([^)]+\)/g, "xxxxxxxxxxxxxxxxxxxx").length, 60)), 4);
  const raw = [...Array(n).keys()].map(len);
  const sum = raw.reduce((a, b) => a + b, 0);
  let widths = raw.map(v => Math.max(900, Math.round(CONTENT_W * v / sum)));
  const scale = CONTENT_W / widths.reduce((a, b) => a + b, 0);
  widths = widths.map(v => Math.floor(v * scale));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "C9D2DF" };
  const borders = { top: border, bottom: border, left: border, right: border };
  const mk = (txt, i, isHead) => {
    const img = /^!\[([^\]]*)\]\(([^)]+)\)$/.exec(txt);
    const children = img ? [image(img[2], mdDir, Math.round(widths[i] / 15) - 12)].filter(Boolean)
      : inline(txt, { size: 18, bold: isHead || undefined });
    return new TableCell({
      borders, width: { size: widths[i], type: WidthType.DXA },
      shading: isHead ? { fill: "EEF2F8", type: ShadingType.CLEAR, color: "auto" } : undefined,
      margins: { top: 60, bottom: 60, left: 100, right: 100 },
      children: [new Paragraph({ children })],
    });
  };
  const hasHead = head.some(h => h);
  const trs = [];
  if (hasHead) trs.push(new TableRow({ tableHeader: true, cantSplit: true, children: head.map((h, i) => mk(h, i, true)) }));
  for (const r of body) trs.push(new TableRow({ cantSplit: true, children: [...Array(n).keys()].map(i => mk(r[i] || "", i, false)) }));
  return new Table({ width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths, rows: trs });
}

// ---------- blocks
let listInstance = 0;
function convert(md, mdDir, opts = {}) {
  const lines = md.replace(/\r/g, "").split("\n");
  const out = [];
  let i = 0, para = [];
  let curNumInstance = null, lastWasNum = false;
  const flush = () => { if (para.length) { out.push(new Paragraph({ children: inline(para.join(" ")), spacing: { after: 120 } })); para = []; } };
  while (i < lines.length) {
    const l = lines[i];
    if (/^```/.test(l)) {
      flush();
      const lang = l.slice(3).trim();
      const code = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) code.push(lines[i++]);
      i++;
      if (lang === "mermaid") {
        out.push(new Paragraph({ children: inline("*The wiring diagram is drawn in the single-page HTML guide (Wiring section).*"), spacing: { after: 120 } }));
      } else {
        for (const c of code) out.push(new Paragraph({ shading: { fill: "F2F4F7", type: ShadingType.CLEAR, color: "auto" }, spacing: { after: 0 },
          children: [new TextRun({ text: c || " ", font: "Consolas", size: 18 })] }));
        out.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
      }
      continue;
    }
    const h = /^(#{1,4})\s+(.*)$/.exec(l);
    if (h) {
      flush();
      const lvl = h[1].length + (opts.shift || 0);
      const level = [HeadingLevel.HEADING_1, HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3, HeadingLevel.HEADING_4][Math.min(lvl, 4)];
      if (lvl <= 1) out.push(new Paragraph({ children: [new PageBreak()] }));
      out.push(new Paragraph({ heading: level, children: inline(h[2]) }));
      i++; lastWasNum = false;
      continue;
    }
    if (/^\|/.test(l)) {
      flush();
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i])) rows.push(lines[i++]);
      out.push(table(rows, mdDir));
      out.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
      continue;
    }
    const im = /^!\[([^\]]*)\]\(([^)]+)\)\s*$/.exec(l);
    if (im) {
      flush();
      const run = image(im[2], mdDir, 620);
      if (run) out.push(new Paragraph({ alignment: AlignmentType.CENTER, children: [run], spacing: { after: 60 } }),
        new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: im[1], italics: true, size: 18, font: FONT, color: "566070" })], spacing: { after: 160 } }));
      i++;
      continue;
    }
    const li = /^(\s*)([-*]|\d+\.)\s+(.*)$/.exec(l);
    if (li) {
      flush();
      const level = Math.min(Math.floor(li[1].length / 2), 2);
      let text = li[3];
      i++;
      while (i < lines.length && /^\s+\S/.test(lines[i]) && !/^\s*([-*]|\d+\.)\s+/.test(lines[i])) text += " " + lines[i++].trim();
      const numbered = /\d+\./.test(li[2]);
      if (numbered) {
        if (level === 0 && !lastWasNum) curNumInstance = ++listInstance;
        if (curNumInstance === null) curNumInstance = ++listInstance;
        out.push(new Paragraph({ numbering: { reference: "num", level, instance: curNumInstance }, children: inline(text), spacing: { after: 60 } }));
        if (level === 0) lastWasNum = true;
      } else {
        out.push(new Paragraph({ numbering: { reference: "bul", level }, children: inline(text), spacing: { after: 60 } }));
        if (level === 0) lastWasNum = false;
      }
      continue;
    }
    if (!l.trim()) { flush(); i++; continue; }
    para.push(l.trim()); i++; lastWasNum = false;
  }
  flush();
  return out;
}

const guide = fs.readFileSync(path.join(ROOT, "docs", "BUILD_GUIDE.md"), "utf8");
const bom = fs.readFileSync(path.join(ROOT, "BOM.md"), "utf8");
const date = new Date().toISOString().slice(0, 10);
const title = [
  new Paragraph({ spacing: { before: 2400, after: 240 }, children: [new TextRun({ text: "R2-D2 Outer Foot Hub-Motor Drive", font: FONT, size: 52, bold: true, color: BLUE })] }),
  new Paragraph({ spacing: { after: 480 }, children: [new TextRun({ text: "Build guide and bill of materials", font: FONT, size: 32 })] }),
  new Paragraph({ spacing: { after: 120 }, children: inline("ZLTECH ZLLG50ASM200 5 in hub motors, ZLAC8015D driver. For Michael Baddley MK3 and Frank Pirz outer-foot shells.") }),
  new Paragraph({ spacing: { after: 120 }, children: inline(`Generated ${date} from motor_drives/docs/BUILD_GUIDE.md and BOM.md. The single-page HTML guide (build_guide.html) has the same content with interactive drawings and tick boxes.`) }),
  new Paragraph({ spacing: { after: 120 }, children: inline("Source: [github.com/jlvandusen/r2d2](https://github.com/jlvandusen/r2d2/tree/main/motor_drives)") }),
];
const heading = (size, before) => ({ run: { font: FONT, size, bold: true, color: BLUE }, paragraph: { spacing: { before, after: 120 }, keepNext: true, keepLines: true } });
const bullets = [0, 1, 2].map(l => ({ level: l, format: LevelFormat.BULLET, text: ["•", "–", "•"][l], alignment: AlignmentType.LEFT,
  style: { paragraph: { indent: { left: 360 * (l + 1), hanging: 280 } } } }));
const nums = [0, 1, 2].map(l => ({ level: l, format: [LevelFormat.DECIMAL, LevelFormat.LOWER_LETTER, LevelFormat.LOWER_ROMAN][l], text: `%${l + 1}.`,
  alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360 * (l + 1), hanging: 320 } } } }));

const doc = new Document({
  creator: "r2d2 motor_drives",
  title: "R2-D2 Foot Drive Build Guide",
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(34, 240) },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(28, 280) },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(24, 220) },
      { id: "Heading4", name: "Heading 4", basedOn: "Normal", next: "Normal", quickFormat: true, ...heading(22, 200) },
    ],
  },
  numbering: { config: [{ reference: "bul", levels: bullets }, { reference: "num", levels: nums }] },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
      new TextRun({ text: "R2-D2 foot drive build guide   ·   page ", font: FONT, size: 16, color: "566070" }),
      new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: "566070" })] })] }) },
    children: [
      ...title,
      ...convert(guide, path.join(ROOT, "docs")),
      ...convert(bom, ROOT),
    ],
  }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(OUT, b); console.log("wrote", OUT, b.length, "bytes"); });
