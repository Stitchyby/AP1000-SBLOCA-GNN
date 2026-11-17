import fs from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import assert from "node:assert/strict";
import { Workbook } from "@oai/artifact-tool";


const sourceDir = "D:/TRANSFORM_Codex/HF/L3-1手动标注数据";
const outputDir = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, "$1"));
const areaM2 = 205.9e-6;
const diameterM = Math.sqrt(4 * areaM2 / Math.PI);

const specifications = [
  { fileName: "fig50_100s上游压力.csv", quantity: "upstream_pressure", sourceUnit: "MPa", factor: 1e6, outputField: "P_upstream_Pa" },
  { fileName: "fig61_100s温度.csv", quantity: "upstream_temperature", sourceUnit: "K", factor: 1, outputField: "T_upstream_K" },
  { fileName: "fig22_100s液体密度.csv", quantity: "upstream_density", sourceUnit: "Mg/m3", factor: 1e3, outputField: "rho_upstream_kg_m3" },
  { fileName: "fig170_200s流量.csv", quantity: "mass_flow", sourceUnit: "kg/s", factor: 1, outputField: "m_dot_kg_s" },
  { fileName: "fig113_100s下游压力.csv", quantity: "backpressure", sourceUnit: "kPa", factor: 1e3, outputField: "Pb_Pa" },
];


function sha256(bytes) {
  return crypto.createHash("sha256").update(bytes).digest("hex");
}


async function readSeries(specification) {
  const sourcePath = path.join(sourceDir, specification.fileName);
  const bytes = await fs.readFile(sourcePath);
  const text = bytes.toString("utf8").replace(/^\uFEFF/, "");
  const lines = text.trimEnd().split(/\r?\n/).filter(Boolean);
  const workbook = await Workbook.fromCSV(text, { sheetName: "Raw" });
  const sheet = workbook.worksheets.getItemAt(0);
  const values = sheet.getRange(`A1:B${lines.length}`).values;
  assert.equal(values.length, lines.length, `${specification.fileName}: row count mismatch`);
  const rawRows = values.map((row, index) => {
    assert.equal(row.length, 2, `${specification.fileName}: expected two columns at row ${index + 1}`);
    const time = Number(row[0]);
    const sourceValue = Number(row[1]);
    assert(Number.isFinite(time) && Number.isFinite(sourceValue), `${specification.fileName}: nonnumeric row ${index + 1}`);
    return {
      time,
      sourceValue,
      siValue: sourceValue * specification.factor,
      originalRow: index + 1,
    };
  }).sort((a, b) => a.time - b.time || a.originalRow - b.originalRow);
  const rows = [];
  const duplicateTimes = [];
  for (let index = 0; index < rawRows.length;) {
    let next = index + 1;
    while (next < rawRows.length && rawRows[next].time === rawRows[index].time) next += 1;
    const group = rawRows.slice(index, next);
    if (group.length > 1) duplicateTimes.push({
      time_s: group[0].time,
      sourceValues: group.map(row => row.sourceValue),
      originalRows: group.map(row => row.originalRow),
    });
    // If a future source contains an exact duplicate, keep its first original
    // row and expose the duplicate in metadata rather than silently averaging.
    const selected = group[0];
    const sourceValue = selected.sourceValue;
    rows.push({
      time: group[0].time,
      sourceValue,
      siValue: sourceValue * specification.factor,
      originalRow: selected.originalRow,
    });
    index = next;
  }
  for (let index = 1; index < rows.length; index += 1) {
    assert(rows[index].time > rows[index - 1].time, `${specification.fileName}: duplicate time ${rows[index].time}`);
  }
  return {
    ...specification,
    rows,
    rawRows,
    duplicateTimes,
    minTime_s: rows[0].time,
    maxTime_s: rows.at(-1).time,
    pointCountRaw: rawRows.length,
    pointCountInterpolation: rows.length,
    sha256: sha256(bytes),
    byteLength: bytes.length,
  };
}


function interpolate(series, time) {
  const rows = series.rows;
  if (time < rows[0].time || time > rows.at(-1).time) return null;
  let lowerIndex = 0;
  let upperIndex = rows.length - 1;
  while (upperIndex - lowerIndex > 1) {
    const middle = Math.floor((lowerIndex + upperIndex) / 2);
    if (rows[middle].time <= time) lowerIndex = middle;
    else upperIndex = middle;
  }
  const lower = rows[lowerIndex];
  if (lower.time === time) return { value: lower.siValue, lower, upper: lower, fraction: 0 };
  const upper = rows[upperIndex];
  if (upper.time === time) return { value: upper.siValue, lower: upper, upper, fraction: 0 };
  const fraction = (time - lower.time) / (upper.time - lower.time);
  return {
    value: lower.siValue + fraction * (upper.siValue - lower.siValue),
    lower,
    upper,
    fraction,
  };
}


function csvCell(value) {
  if (value === null || value === undefined || Number.isNaN(value)) return "";
  const text = String(value);
  return /[,"\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}


async function writeCsv(fileName, header, rows) {
  const lines = [header, ...rows].map(row => row.map(csvCell).join(","));
  await fs.writeFile(path.join(outputDir, fileName), `${lines.join("\r\n")}\r\n`, "utf8");
}


const sources = await Promise.all(specifications.map(readSeries));
const byQuantity = Object.fromEntries(sources.map(source => [source.quantity, source]));
const commonStartRaw = Math.max(...sources.map(source => source.minTime_s));
const commonEndRaw = Math.min(...sources.map(source => source.maxTime_s));
const startSecond = Math.ceil(commonStartRaw);
const endSecond = Math.floor(commonEndRaw);
assert(startSecond <= endSecond, "The newly digitized curves have no common integer-second interval");

const dataRows = [];
const auditRows = [];
for (let time = startSecond; time <= endSecond; time += 1) {
  const samples = Object.fromEntries(sources.map(source => [source.quantity, interpolate(source, time)]));
  assert(Object.values(samples).every(sample => sample !== null), `Unexpected missing interpolation at ${time} s`);
  const massFlow = samples.mass_flow.value;
  dataRows.push({
    time_s: time,
    P_upstream_Pa: samples.upstream_pressure.value,
    T_upstream_K: samples.upstream_temperature.value,
    Pb_Pa: samples.backpressure.value,
    rho_upstream_kg_m3: samples.upstream_density.value,
    m_dot_kg_s: massFlow,
    G_exp_kg_m2_s: massFlow / areaM2,
    A_break_m2: areaM2,
    D_eq_m: diameterM,
    pressure_source: byQuantity.upstream_pressure.fileName,
    temperature_source: byQuantity.upstream_temperature.fileName,
    density_source: byQuantity.upstream_density.fileName,
    flow_source: byQuantity.mass_flow.fileName,
    backpressure_source: byQuantity.backpressure.fileName,
    interpolation: "bounded_piecewise_linear",
    record_scope: `complete_${startSecond}_${endSecond}s_1s_manual_redigitized`,
  });
  const audit = { time_s: time };
  for (const source of sources) {
    const sample = samples[source.quantity];
    audit[`${source.quantity}_source`] = source.fileName;
    audit[`${source.quantity}_lower_time_s`] = sample.lower.time;
    audit[`${source.quantity}_upper_time_s`] = sample.upper.time;
    audit[`${source.quantity}_fraction`] = sample.fraction;
  }
  auditRows.push(audit);
}

const rawRows = [];
for (const source of sources) {
  for (const row of source.rawRows) {
    rawRows.push({
      source_file: source.fileName,
      quantity: source.quantity,
      source_unit: source.sourceUnit,
      source_row_original: row.originalRow,
      time_s: row.time,
      source_value: row.sourceValue,
      si_value: row.siValue,
      used_for_interpolation: source.rows.some(
        selected => selected.time === row.time && selected.originalRow === row.originalRow,
      ),
    });
  }
}

const dataFile = `L3_1_manual_complete_${startSecond}_${endSecond}s_1s.csv`;
const auditFile = `L3_1_manual_interpolation_audit_${startSecond}_${endSecond}s_1s.csv`;
const rawFile = "L3_1_manual_raw_points_sorted.csv";
const dataHeader = Object.keys(dataRows[0]);
const auditHeader = Object.keys(auditRows[0]);
const rawHeader = Object.keys(rawRows[0]);
await writeCsv(dataFile, dataHeader, dataRows.map(row => dataHeader.map(key => row[key])));
await writeCsv(auditFile, auditHeader, auditRows.map(row => auditHeader.map(key => row[key])));
await writeCsv(rawFile, rawHeader, rawRows.map(row => rawHeader.map(key => row[key])));

const metadata = {
  operation: "LOFT L3-1 newly redigitized curves; stable time sort; bounded piecewise-linear interpolation; 1 s grid",
  generatedAtUtc: new Date().toISOString(),
  sourceDirectory: sourceDir,
  sourceSelection: "Only the five newly named manual files are used. Earlier digitizations are not merged or used as fallback.",
  firstCsvRowPolicy: "Every input CSV row is numeric source data; no header row is discarded.",
  duplicateTimePolicy: "The user removed the former density CSV row 39 at 18.90861806116044 s. The retained row has 0.7242525244966596 Mg/m3; the current five input files contain no duplicate timestamps.",
  sourceCorrection: {
    fileName: "fig22_100s液体密度.csv",
    action: "Deleted at user request",
    originalRowAtDecision: 39,
    time_s: 18.90861806116044,
    deletedValue_Mg_m3: 0.7158210798069368,
    retainedOriginalRow: 38,
    retainedValue_Mg_m3: 0.7242525244966596,
  },
  commonCoverageRaw_s: { start: commonStartRaw, end: commonEndRaw },
  completeDataset: { fileName: dataFile, start_s: startSecond, end_s: endSecond, step_s: 1, rows: dataRows.length },
  interpolationAudit: auditFile,
  rawPoints: rawFile,
  interpolation: "Linear between adjacent time-sorted digitized points; no extrapolation.",
  constants: {
    breakArea_m2: areaM2,
    equivalentDiameter_m: diameterM,
    massFluxDefinition: "G_exp_kg_m2_s = m_dot_kg_s / breakArea_m2",
  },
  units: {
    P_upstream_Pa: "Pa (fig50 source MPa multiplied by 1e6)",
    T_upstream_K: "K",
    Pb_Pa: "Pa (fig113 source kPa multiplied by 1e3)",
    rho_upstream_kg_m3: "kg/m3 (fig22 source Mg/m3 multiplied by 1e3)",
    m_dot_kg_s: "kg/s",
  },
  caveats: [
    "Rows on the 1 s grid are correlated interpolated samples from one transient, not independent experiments.",
    "The common interval is limited by the latest source start (mass flow) and earliest source end (density).",
    "The fig113 file name says 100 s, but its numeric time column extends beyond 900 s; the database uses only the common 23-99 s interval.",
    "Measured backpressure is not throat critical pressure.",
  ],
  sources: sources.map(source => ({
    fileName: source.fileName,
    quantity: source.quantity,
    sourceUnit: source.sourceUnit,
    siOutputField: source.outputField,
    conversionFactorToSI: source.factor,
    pointCountRaw: source.pointCountRaw,
    pointCountInterpolation: source.pointCountInterpolation,
    duplicateTimes: source.duplicateTimes,
    minTime_s: source.minTime_s,
    maxTime_s: source.maxTime_s,
    sha256: source.sha256,
    byteLength: source.byteLength,
  })),
};
await fs.writeFile(path.join(outputDir, "L3_1_manual_dataset_metadata.json"), `${JSON.stringify(metadata, null, 2)}\n`, "utf8");

const readme = `# LOFT L3-1重新手动标注数据库

本目录只使用2026-10-11新增的五条人工标注曲线，不混用旧标注，也不外推。

- 主表：\`${dataFile}\`，${startSecond}–${endSecond} s，1 s间隔，共${dataRows.length}行。
- 原始点：\`${rawFile}\`，保留CSV首行、原始行号、源单位和SI换算值。
- 插值审计：\`${auditFile}\`，逐点记录每个物理量采用的上下标注点及插值比例。
- 元数据：\`L3_1_manual_dataset_metadata.json\`，记录源文件哈希、单位、覆盖范围和限制。

所有源文件均为无表头的两列数字CSV。先按时间稳定排序，再进行有界分段线性插值。共同区间由流量曲线起点22.6436 s和密度曲线终点99.6189 s限制，所以整数秒数据库为23–99 s。
`;
await fs.writeFile(path.join(outputDir, "README.md"), readme, "utf8");

const generatedText = await fs.readFile(path.join(outputDir, dataFile), "utf8");
const verificationWorkbook = await Workbook.fromCSV(generatedText, { sheetName: "UniformData" });
verificationWorkbook.recalculate();
const verificationSheet = verificationWorkbook.worksheets.getItemAt(0);
const verificationValues = verificationSheet.getRange(`A1:P${dataRows.length + 1}`).values;
assert.equal(verificationValues.length, dataRows.length + 1, "Generated CSV verification row count mismatch");
assert.equal(Number(verificationValues[1][0]), startSecond, "Generated CSV first time mismatch");
assert.equal(Number(verificationValues.at(-1)[0]), endSecond, "Generated CSV last time mismatch");
const inspection = await verificationWorkbook.inspect({
  kind: "table",
  sheetId: "UniformData",
  range: "A1:G6",
  include: "values,formulas",
  tableMaxRows: 6,
  tableMaxCols: 7,
  maxChars: 4000,
});

console.log(JSON.stringify({
  outputDir,
  dataFile,
  rows: dataRows.length,
  startSecond,
  endSecond,
  commonStartRaw,
  commonEndRaw,
  sourcePointCounts: Object.fromEntries(sources.map(source => [source.fileName, source.pointCountRaw])),
  artifactToolInspection: inspection.ndjson,
}, null, 2));
