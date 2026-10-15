// Збирання розділу 1 у .docx.
// Запуск: NODE_PATH=<scratchpad>/node_modules node build.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType,
  AlignmentType, HeadingLevel, BorderStyle, ShadingType, LevelFormat, Header, PageNumber,
  PageBreak, VerticalAlign, Tab,
} = require("docx");

const BIB = require("./bib.js");
// Специфікація документа: node build.js <spec.js>; spec експортує { ch, out, bibTitle, title, registry, blocks }
const SPEC = require(path.resolve(process.argv[2] || path.join(__dirname, "spec_ch1.js")));
const CONTENT = SPEC.blocks;
const CH = SPEC.ch;
const OUT = SPEC.out;

// ---------- Параметри сторінки (ДСТУ 3008:2015, типові вимоги ЗВО) ----------
const MM = 56.7; // dxa в 1 мм
const PAGE = { w: 11906, h: 16838, left: Math.round(30 * MM), right: Math.round(15 * MM), top: Math.round(20 * MM), bottom: Math.round(20 * MM) };
const TEXT_W = PAGE.w - PAGE.left - PAGE.right; // ≈ 9355
const FONT = "Times New Roman";
const INDENT = 709; // 1,25 см

// ---------- Нумерація посилань у порядку першої появи ----------
const order = [];
const CIT = /\[@([^\]]+)\]/g;
function collect(s) {
  if (!s) return;
  for (const m of s.matchAll(CIT)) for (const k of m[1].split(";").map((x) => x.trim().replace(/^@/, ""))) {
    if (!BIB[k]) throw new Error("Немає в bib.js: " + k);
    if (!order.includes(k)) order.push(k);
  }
}
for (const b of CONTENT) {
  if (b.p) collect(b.p);
  if (b.note) collect(b.note);
  if (b.where) collect(b.where);
  if (b.list) b.list.forEach(collect);
  if (b.fig) collect(b.fig.caption);
  if (b.table) { collect(b.table.caption); b.table.rows.forEach((r) => r.forEach(collect)); }
}
const num = (k) => order.indexOf(k) + 1;
// Перехресні посилання: блоки fig/table можуть мати id; у тексті [#id] → номер «1.N»
const LABEL = {};
{
  let fN = 0, tN = 0, eN = 0;
  for (const b of CONTENT) {
    if (b.fig) { fN++; if (b.fig.id) LABEL[b.fig.id] = `${CH}.${fN}`; }
    if (b.table) { tN++; if (b.table.id) LABEL[b.table.id] = `${CH}.${tN}`; }
    if (b.formula) { eN++; if (b.id) LABEL[b.id] = `${CH}.${eN}`; }
  }
}
const REF = /\[#([\w-]+)\]/g;
const refs = (s) => s.replace(REF, (_, id) => { if (!LABEL[id]) throw new Error("Немає мітки: " + id); return LABEL[id]; });
const cite = (s) => refs(s.replace(CIT, (_, g) => "[" + g.split(";").map((x) => num(x.trim().replace(/^@/, ""))).sort((a, b) => a - b).join(", ") + "]"));

// ---------- Конструктори ----------
const run = (text, o = {}) => new TextRun({ text: text.replace(/\\([_^])/g, "$1"), font: o.font || FONT, size: o.size || 28, bold: o.bold, italics: o.italics });
// Текст із нижніми індексами: x_k, p_i, SQI_{0,05}
// і верхніми: e^{−λt}, σ^2. Буквальні \_ і \^ не перетворюються.
const SUB = /(?<!\\)([_^])(\{[^}]+\}|[A-Za-zА-Яа-яіїєґ0-9]+)/g;
// **жирний** фрагмент → окремий прогін із bold
function rich(text, o = {}) {
  if (text.includes("**")) {
    return text.split("**").flatMap((seg, i) => (seg ? richSub(seg, i % 2 ? { ...o, bold: true } : o) : []));
  }
  return richSub(text, o);
}
function richSub(text, o = {}) {
  const out = []; let last = 0;
  for (const m of text.matchAll(SUB)) {
    if (m.index > last) out.push(run(text.slice(last, m.index), o));
    const sup = m[1] === "^";
    out.push(new TextRun({ text: m[2].replace(/^\{|\}$/g, ""), font: FONT, size: o.size || 28, italics: o.italics, bold: o.bold,
      subScript: !sup, superScript: sup }));
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(run(text.slice(last), o));
  return out;
}
const para = (text, o = {}) => new Paragraph({
  alignment: o.align ?? AlignmentType.JUSTIFIED,
  indent: o.noIndent ? undefined : { firstLine: o.firstLine ?? INDENT },
  spacing: { line: o.line ?? 360, before: o.before ?? 0, after: o.after ?? 0 },
  keepNext: o.keepNext, keepLines: o.keepLines,
  children: Array.isArray(text) ? text : (o.plain ? [run(cite(text), o)] : rich(cite(text), o)),
});

let tableN = 0, figN = 0, listN = 0, formulaN = 0;
const numberingConfigs = [];
const children = [];

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

const border = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const borders = { top: border, bottom: border, left: border, right: border };

for (const b of CONTENT) {
  if (b.h1) {
    const lines = b.h1.split("\n");
    lines.forEach((ln, i) => children.push(new Paragraph({
      heading: i === 0 ? HeadingLevel.HEADING_1 : undefined,
      alignment: AlignmentType.CENTER,
      spacing: { line: 360, after: i === lines.length - 1 ? 360 : 0 },
      keepNext: true,
      children: [run(ln, { bold: true })],
    })));
  } else if (b.h2) {
    children.push(new Paragraph({
      heading: HeadingLevel.HEADING_2,
      indent: { firstLine: INDENT },
      spacing: { line: 360, before: 360, after: 240 },
      keepNext: true,
      children: [run(b.h2, { bold: true })],
    }));
  } else if (b.h3) {
    children.push(new Paragraph({
      heading: HeadingLevel.HEADING_3,
      indent: { firstLine: INDENT },
      spacing: { line: 360, before: 240, after: 120 },
      keepNext: true,
      children: rich(b.h3, { bold: true }),
    }));
  } else if (b.p) {
    children.push(para(b.p));
  } else if (b.list) {
    const ref = "list" + (++listN);
    numberingConfigs.push({
      reference: ref,
      levels: [{ level: 0, format: b.numbered ? LevelFormat.DECIMAL : LevelFormat.BULLET, text: b.numbered ? "%1)" : "–",
        alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 0, firstLine: INDENT } }, run: { font: FONT, size: 28 } } }],
    });
    b.list.forEach((it) => children.push(new Paragraph({
      numbering: { reference: ref, level: 0 },
      alignment: AlignmentType.JUSTIFIED,
      spacing: { line: 360 },
      children: rich(cite(it)),
    })));
  } else if (b.table) {
    const t = b.table; tableN++;
    const sum = t.widths.reduce((a, c) => a + c, 0);
    const W = t.widths.map((w) => Math.floor((w * TEXT_W) / sum));
    W[W.length - 1] += TEXT_W - W.reduce((a, c) => a + c, 0);
    children.push(para(`Таблиця ${CH}.${tableN} – ${cite(t.caption)}`, { align: AlignmentType.LEFT, before: 240, after: 120, keepNext: true }));
    // t.fs — кегль у пів-пунктах (типово 24 = 12 pt); t.center — індекси колонок з центруванням; t.boldRows — індекси рядків жирним
    const cell = (text, w, head, ci, ri) => new TableCell({
      borders, width: { size: w, type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
      shading: head ? { fill: "EDEDED", type: ShadingType.CLEAR, color: "auto" }
        : (t.boldRows || []).includes(ri) ? { fill: "F3F3F3", type: ShadingType.CLEAR, color: "auto" } : undefined,
      margins: { top: 30, bottom: 30, left: 70, right: 70 },
      children: [new Paragraph({ alignment: head || (t.center || []).includes(ci) ? AlignmentType.CENTER : AlignmentType.LEFT, spacing: { line: 240 },
        children: rich(cite(text), { size: t.fs || 24, bold: head || (t.boldRows || []).includes(ri) }) })],
    });
    children.push(new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: W,
      rows: [
        new TableRow({ tableHeader: true, children: t.head.map((h, i) => cell(h, W[i], true, i, -1)) }),
        ...t.rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, W[i], false, i, ri)) })),
      ],
    }));
    children.push(para("", { after: 120 }));
  } else if (b.formula) {
    formulaN++;
    children.push(new Paragraph({ alignment: AlignmentType.LEFT, spacing: { line: 360, before: 120, after: 120 }, keepLines: true,
      tabStops: [{ type: "center", position: Math.round(TEXT_W / 2) }, { type: "right", position: TEXT_W }],
      children: [new TextRun({ font: FONT, size: 28, children: [new Tab()] }), ...rich(b.formula, { italics: true }),
        new TextRun({ font: FONT, size: 28, children: [new Tab(), `(${CH}.${formulaN})`] })] }));
  } else if (b.note) {
    children.push(para(b.note, { noIndent: true, size: 24, line: 240, after: 200 }));
  } else if (b.where) {
    children.push(para(cite(b.where), { noIndent: true }));
  } else if (b.fig) {
    figN++;
    const file = path.join(__dirname, b.fig.file);
    const { w, h } = pngSize(file);
    const wpx = Math.round((b.fig.width / 2.54) * 96);
    const hpx = Math.round((wpx * h) / w);
    children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 240, after: 120 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: wpx, height: hpx },
        altText: { title: `Рисунок ${CH}.${figN}`, description: b.fig.caption, name: `fig${CH}_${figN}` } })] }));
    children.push(para(`Рисунок ${CH}.${figN} – ${cite(b.fig.caption)}`, { align: AlignmentType.CENTER, noIndent: true, after: 240 }));
  }
}

// ---------- Список джерел (пропускається, якщо bibTitle не задано) ----------
if (SPEC.bibTitle) {
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(new Paragraph({ heading: HeadingLevel.HEADING_2, alignment: AlignmentType.CENTER, spacing: { line: 360, after: 240 },
  children: [run(SPEC.bibTitle, { bold: true })] }));
order.forEach((k, i) => children.push(para(`${i + 1}. ${BIB[k].text}`, { plain: true })));
}

const doc = new Document({
  creator: "Автор дипломної роботи",
  title: SPEC.title,
  styles: {
    default: { document: { run: { font: FONT, size: 28 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: "000000" }, paragraph: { outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: "000000" }, paragraph: { outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: "000000" }, paragraph: { outlineLevel: 2 } },
    ],
  },
  numbering: { config: numberingConfigs },
  sections: [{
    properties: { page: { size: { width: PAGE.w, height: PAGE.h },
      margin: { top: PAGE.top, bottom: PAGE.bottom, left: PAGE.left, right: PAGE.right, header: 567 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 28 })] })] }) },
    children,
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  // Реєстр джерел у Markdown (для нотаток), упорядкований як у розділі + невикористані
  const rest = Object.keys(BIB).filter((k) => !order.includes(k));
  const md = ["# Реєстр джерел (автоматично з bib.js)", "", "| № у розд. 1 | Ключ | Вериф. | PDF | Опис за ДСТУ 8302:2015 |", "|---|---|---|---|---|",
    ...order.map((k, i) => `| ${i + 1} | ${k} | ${BIB[k].v} | ${BIB[k].pdf ? "так" : ""} | ${BIB[k].text.replace(/\|/g, "/")} |`),
    ...rest.map((k) => `| — | ${k} | ${BIB[k].v} | ${BIB[k].pdf ? "так" : ""} | ${BIB[k].text.replace(/\|/g, "/")} |`)];
  // реєстр пишемо лише для специфікації, що його вказує (розділ 1) — інакше кожне збирання перезаписувало б нумерацію
  if (SPEC.registry) fs.writeFileSync(SPEC.registry, md.join("\n"), "utf8");
  console.log(`OK: ${OUT}\nджерел: ${order.length} (не використано: ${rest.join(", ") || "—"}), таблиць: ${tableN}, рисунків: ${figN}`);
});
