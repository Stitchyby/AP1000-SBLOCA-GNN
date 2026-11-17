import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import { Workbook } from '@oai/artifact-tool';

const sourceDir = 'D:/TRANSFORM_Codex/HF/L3-1\u624b\u52a8\u6807\u6ce8\u6570\u636e';
const outputDir = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1'));
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const reports = [];

for (const name of ['fig22', 'fig170']) {
  const sourcePath = path.join(sourceDir, `${name}.csv`);
  const original = await fs.readFile(sourcePath);
  const csvText = original.toString('utf8').replace(/^\uFEFF/, '');
  const lines = csvText.trimEnd().split(/\r?\n/);
  const workbook = await Workbook.fromCSV(csvText, { sheetName: 'Source' });
  const sheet = workbook.worksheets.getItemAt(0);
  const values = sheet.getRange(`A1:B${lines.length}`).values;
  const rows = values.map((row, index) => {
    assert.equal(row.length, 2);
    assert.equal(lines[index].split(',').length, 2);
    assert(row.every(value => value !== null && String(value).trim() !== ''));
    const numbers = row.map(Number);
    assert(numbers.every(Number.isFinite));
    return { index, numbers, line: lines[index] };
  });
  const sorted = [...rows].sort((a, b) => a.numbers[0] - b.numbers[0]);
  assert(sorted.every((row, i) => i === 0 || row.numbers[0] > sorted[i - 1].numbers[0]));
  sheet.getRange(`A1:B${rows.length}`).values = sorted.map(row => row.numbers);
  const prepared = sheet.getRange(`A1:B${rows.length}`).values;
  assert.deepEqual(prepared, sorted.map(row => row.numbers));
  assert.deepEqual(sorted.map(row => row.line).sort(), lines.slice().sort());
  const outputPath = path.join(outputDir, `${name}_sorted.csv`);
  // Preserve each original numeric token; only reorder complete records.
  await fs.writeFile(outputPath, `${sorted.map(row => row.line).join('\r\n')}\r\n`, 'utf8');
  const saved = (await fs.readFile(outputPath, 'utf8')).trimEnd().split(/\r?\n/);
  assert.deepEqual(saved, sorted.map(row => row.line));
  assert.equal(hash(await fs.readFile(sourcePath)), hash(original));
  reports.push({ sourcePath, sourceSha256: hash(original), outputPath,
    count: rows.length, minTime_s: sorted[0].numbers[0],
    maxTime_s: sorted.at(-1).numbers[0],
    originalBackwardRows: rows.slice(1).filter((row, i) => row.numbers[0] < rows[i].numbers[0]).map(row => row.index + 1),
    sortedRowToOriginalRow: sorted.map(row => row.index + 1),
    checks: { originalUnchanged: true, allRecordsPreserved: true, strictlyIncreasingTime: true },
  });
}
await fs.writeFile(path.join(outputDir, 'sorting_audit.json'), JSON.stringify({
  operation: 'Stable ascending time sort only; no interpolation, smoothing, deletion or value changes.',
  reports,
}, null, 2), 'utf8');
console.log(JSON.stringify(reports.map(({ sortedRowToOriginalRow, ...report }) => report), null, 2));
