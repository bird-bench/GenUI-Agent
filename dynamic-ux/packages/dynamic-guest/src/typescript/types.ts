import { RawSourceMap } from "source-map-js";
import { TranspileDiagnostic } from "../error/types";
import ts from "typescript";

export type FileEntry = [filePath: string, text: string];

export interface TranspileOptions
    extends Omit<ts.CompilerOptions, "module" | "moduleResolution" | "rootDir" | "sourceRoot"> {
    tscServerBaseUrl?: string;
    tscApiRoute?: string;
}

export interface TypescriptProject {
    files: FileEntry[];
    rootFilePaths: string[];
    optionOverrides?: ts.CompilerOptions;
}

export type SourceMapEntry = [filePath: string, sourceMap: RawSourceMap];

export interface TranspileResult {
    buildDirName: string;
    files: FileEntry[];
    sourceMaps: SourceMapEntry[];
    diagnostics: TranspileDiagnostic[];
    liveFilePaths: string[];
}

export type Exports = Record<string, any>;
