//@ts-check

import path from "node:path";
import fs from "node:fs";
import { glob } from "glob";

const libContextDirName = "lib-context";
const outputJsFileName = "index.js";
const outputDtsFileName = "index.d.ts";
const libDirNames = ["components", "hooks", "lib"];
const outDir = "lib";
const srcDir = "src";
const generatedDirName = "generated";
const jsonFileName = "modules.json";

/** @type {[RegExp, string][]} */
const replacements = [
    [/^export declare /gm, "export "], // Redundant if wrapped in `declare module`
    [/^declare /gm, ""], // Redundant if wrapped in `declare module`
    [/^\/\/# source.*$/gm, ""], // Don't need source mappings
    [/import\("react\/jsx-runtime"\)\./gm, ""], // Don't need this prefixing every use of JSX
    [/^import.*from "react";$/gm, ""], // Don't need "react" imports
    [/^import.*from ".\/[a-zA-Z0-9]+";$/gm, ""], // Don't need self-imports
    [/\r\n/g, "\n"], // Normalize line endings
    [/\n+/g, "\n"], // Clean up missing lines left by other replacements
];

/**
 * @argument {string} file
 */
function cleanDts(file) {
    for (const [regex, replacement] of replacements) {
        file = file.replace(regex, replacement);
    }
    return file.trim();
}

/**
 * @param {string} file
 */
function findExports(file) {
    const exports = [];
    const r1 = /export\s+(?:type|const|let|var|function|class)\s+(\w+)/g;
    let match;
    while ((match = r1.exec(file)) !== null) {
        exports.push(match[1]);
    }
    const r2 = /export\s+{([^}]+)}/g;
    while ((match = r2.exec(file)) !== null) {
        exports.push(...match[1].split(",").map((s) => s.trim()).filter(e => e.length > 0));
    }
    return exports;
}

/** @type {{ modName: string, exports: string[], types: string, source: string }[]} */
const modules = [];

const dtsFilePaths = glob.sync(`{${libDirNames.join(",")}}/**/*.d.ts`, { cwd: outDir }).sort();

for (let i = 0; i < dtsFilePaths.length; i++) {
    const modName = dtsFilePaths[i].replace(/\\/g, "/").replace(/\.d\.ts$/, "");
    const tsSrcFilePath = path.join(srcDir, modName + ".ts");
    const tsxSrcFilePath = path.join(srcDir, modName + ".tsx");
    const dtsFile = fs.readFileSync(path.join(outDir, modName + ".d.ts"), "utf-8");
    const exports = findExports(dtsFile);
    const types = cleanDts(dtsFile);
    const tsFile = fs.existsSync(tsSrcFilePath) ? fs.readFileSync(tsSrcFilePath, "utf-8") : undefined;
    const tsxFile = fs.existsSync(tsxSrcFilePath) ? fs.readFileSync(tsxSrcFilePath, "utf-8") : undefined;
    const source = (tsFile ?? tsxFile ?? "").replace(/\r\n/g, "\n").trim();
    modules.push({ modName, exports, types, source });
}

if (!fs.existsSync(libContextDirName)) {
    fs.mkdirSync(libContextDirName);
}

const jsFile = `
const modules = ${JSON.stringify(modules, null, 4)};
export default modules;
`.trim();

const dtsFile = `
declare const modules: { modName: string, exports: string[], types: string, source: string }[];
export default modules;
`.trim();

fs.writeFileSync(path.join(libContextDirName, outputJsFileName), jsFile);
fs.writeFileSync(path.join(libContextDirName, outputDtsFileName), dtsFile);

if (!fs.existsSync(generatedDirName)) {
    fs.mkdirSync(generatedDirName);
}

fs.writeFileSync(path.join(generatedDirName, jsonFileName), JSON.stringify(modules, null, 4));
