import type ts from "typescript";
import { FileEntry, SourceMapEntry, TranspileResult } from "./types";

export interface TscRequest {
    buildDirName: string;
    files: FileEntry[];
    rootFilePaths: string[];
    options: ts.CompilerOptions;
}

export interface TscResult extends TranspileResult {
    stats: {
        getSourceFileCount: number;
        directoryExistsCount: number;
        fileExistsCount: number;
        readFileCount: number;
        writeFileCount: number;
        transpileTimeMs: number;
    };
}

export interface TscHost {
    server: boolean;
    ts: typeof ts;
    currentDir: string;
    directoryExists: (directoryPath: string) => boolean;
    fileExists: (filePath: string) => boolean;
    readFile: (filePath: string) => string | undefined;
}

export function tsc({ buildDirName, files, rootFilePaths, options }: TscRequest, tscHost: TscHost): TscResult {
    const startMs = performance.now();

    const ts = tscHost.ts;

    const stats: TscResult["stats"] = {
        getSourceFileCount: 0,
        directoryExistsCount: 0,
        fileExistsCount: 0,
        readFileCount: 0,
        writeFileCount: 0,
        transpileTimeMs: 0,
    };

    const fileMap = new Map<string, string>(files);
    const liveSet = new Set<string>();

    const directories = new Set<string>();
    for (const filePath of fileMap.keys()) {
        const parts = filePath.split("/");
        if (parts.length > 1) {
            let dir = parts[0];
            directories.add(dir);
            for (let i = 1; i < parts.length - 1; i++) {
                dir = dir + "/" + parts[i];
                directories.add(dir);
            }
        }
    }

    const compilerHost: ts.CompilerHost = {
        getSourceFile: (filePath, languageVersionOrOptions, _onError, _shouldCreateNewSourceFile) => {
            stats.getSourceFileCount++;
            // console.log("getSourceFile", filePath);
            const bnIndex = filePath.indexOf(buildDirName);
            if (bnIndex >= 0) {
                filePath = filePath.slice(bnIndex);
                const text = fileMap.get(filePath);
                if (text !== undefined) {
                    liveSet.add(filePath);
                    return ts.createSourceFile(filePath, text, languageVersionOrOptions, true);
                }
                return undefined;
            }
            if (tscHost.fileExists(filePath)) {
                return ts.createSourceFile(filePath, tscHost.readFile(filePath) ?? "", languageVersionOrOptions, true);
            }
            return undefined;
        },
        writeFile: (filePath, text, _writeByteOrderMark, _onError, _sourceFiles, _data) => {
            stats.writeFileCount++;
            // console.log("writeFile", filePath);
            const bnIndex = filePath.indexOf(buildDirName);
            if (bnIndex >= 0) {
                filePath = filePath.slice(bnIndex);
            }
            // Make `eval` generate stack traces with the right file names in them (instead of "<anonymous>" or "unknown")
            if (filePath.endsWith(".js")) {
                text += `\n//# sourceURL=${filePath}`;
            }
            fileMap.set(filePath, text);
        },
        getDefaultLibFileName: () => ts.getDefaultLibFileName(options),
        getDefaultLibLocation: tscHost.server
            ? () => {
                  const filePath = ts.getDefaultLibFilePath(options);
                  const lastSlash = filePath.lastIndexOf("/");
                  return lastSlash >= 0 ? filePath.slice(0, lastSlash) : filePath;
              }
            : undefined,
        useCaseSensitiveFileNames: () => true,
        getCanonicalFileName: (filePath) => filePath,
        getCurrentDirectory: () => tscHost.currentDir,
        getNewLine: () => "\n",
        directoryExists: (directoryPath) => {
            stats.directoryExistsCount++;
            // console.log("directoryExists", directoryPath);
            const bnIndex = directoryPath.indexOf(buildDirName);
            if (bnIndex >= 0) {
                return directories.has(directoryPath.slice(bnIndex));
            }
            return tscHost.directoryExists(directoryPath);
        },
        fileExists: (filePath) => {
            stats.fileExistsCount++;
            // console.log("fileExists", filePath);
            const bnIndex = filePath.indexOf(buildDirName);
            if (bnIndex >= 0) {
                filePath = filePath.slice(bnIndex);
                if (fileMap.has(filePath)) {
                    liveSet.add(filePath);
                    return true;
                }
                return false;
            }
            return tscHost.fileExists(filePath);
        },
        readFile: (filePath) => {
            stats.readFileCount++;
            // console.log("readFile", filePath);
            const bnIndex = filePath.indexOf(buildDirName);
            if (bnIndex >= 0) {
                filePath = filePath.slice(bnIndex);
                if (fileMap.has(filePath)) {
                    liveSet.add(filePath);
                    return fileMap.get(filePath);
                }
                return undefined;
            }
            return tscHost.readFile(filePath);
        },
    };

    const program = ts.createProgram(rootFilePaths, options, compilerHost);

    const emitResult = program.emit();
    const diagnostics = options.noCheck
        ? emitResult.diagnostics
        : ts.getPreEmitDiagnostics(program).concat(emitResult.diagnostics);

    const errors = diagnostics.map((diagnostic) => {
        if (diagnostic.file) {
            const { line, character } = ts.getLineAndCharacterOfPosition(diagnostic.file, diagnostic.start ?? 0);
            const message = ts.flattenDiagnosticMessageText(diagnostic.messageText, "\n");
            let filePath = diagnostic.file.fileName;
            if (filePath !== undefined) {
                const bnIndex = filePath.indexOf(buildDirName);
                filePath = bnIndex >= 0 ? filePath.slice(bnIndex) : filePath;
            }
            // TSC's line and character are 0-based, but we want 1-based
            return { filePath, line: line + 1, column: character + 1, message };
        }
        const message = ts.flattenDiagnosticMessageText(diagnostic.messageText, "\n");
        return { filePath: undefined, line: undefined, column: undefined, message };
    });

    const allFiles = Array.from(fileMap.entries());
    const liveFilePaths = Array.from(liveSet.keys());
    const sourceMaps: SourceMapEntry[] = [];

    for (const [filePath, text] of fileMap.entries()) {
        // Look for inline source map
        let m = /^\/\/# sourceMappingURL=data:application\/json;base64,(.*)$/m.exec(text);
        if (m) {
            sourceMaps.push([filePath, JSON.parse(atob(m[1]))]);
            continue;
        }
        // Look for external source map
        m = /^\/\/# sourceMappingURL=(.*)$/m.exec(text);
        if (m) {
            const map = fileMap.get(m[1]);
            if (map !== undefined) {
                sourceMaps.push([filePath, JSON.parse(map)]);
            }
        }
    }

    stats.transpileTimeMs = Math.round(performance.now() - startMs);

    return { buildDirName, files: allFiles, sourceMaps, liveFilePaths, diagnostics: errors, stats };
}
