import ts from "typescript";
import { FileEntry, TranspileOptions, TranspileResult, TypescriptProject } from "./types";
import { normalizePath } from "../common/util";
import { tsc, TscRequest, TscResult } from "./tsc";
import { defaultTscApiRoute } from "../server/options";

export const defaultOptionOverrides = {
    allowJs: true,
    allowUnusedLabels: true,
    allowUnreachableCode: true,
    emitDecoratorMetadata: true,
    esModuleInterop: true,
    experimentalDecorators: true,
    forceConsistentCasingInFileNames: true,
    inlineSourceMap: true,
    isolatedModules: true,
    jsx: ts.JsxEmit.React,
    lib: ["lib.dom.d.ts", "lib.dom.iterable.d.ts", "lib.esnext.d.ts"],
    module: ts.ModuleKind.CommonJS,
    moduleResolution: ts.ModuleResolutionKind.Node10,
    noCheck: true, // Default to transpiling in-proc
    noFallthroughCasesInSwitch: true,
    noImplicitAny: true, // Not giving types to arguments defeats the purpose of typechecking
    noImplicitOverride: false,
    noImplicitReturns: true, // This seems easy for a model to always do
    noImplicitThis: true, // Similar reasoning to noImplicitAny
    noPropertyAccessFromIndexSignature: false,
    noUncheckedIndexedAccess: false,
    noUncheckedSideEffectImports: false,
    noUnusedLocals: false,
    noUnusedParameters: false,
    removeComments: false,
    resolveJsonModule: true,
    rootDir: ".",
    skipLibCheck: true,
    // sourceMap: true,
    // Important: sourceRoot: "." ensures source maps retain full relative file paths so stack traces will retain them
    // too after being mapped back to sources
    sourceRoot: ".",
    strict: true,
    target: ts.ScriptTarget.ESNext,
    useDefineForClassFields: true,

    tscServerBaseUrl: "",
    tscApiRoute: defaultTscApiRoute,
} as const satisfies TranspileOptions;

const style = "color: black; background: #ffddee; font-weight: bold;";

function generateBuildDirName() {
    return "$" + Math.random().toString(36).slice(2, 10);
}

export function stripBuildDir(filePath: string) {
    const m = /^\$[a-z0-9]+\/(.*)/.exec(filePath);
    return m ? m[1] : filePath;
}

/**
 * Transpiles the files in the given in-memory project, starting from its root files. Returns all of the files (source
 * and transpiled), source maps for transpiled files, transpile diagnostics, and live file paths.
 *
 * If `project.optionOverrides.noCheck` is `true` (the default) then transpiling is done in-proc and takes tens of
 * milliseconds.
 *
 * Otherwise, an API call is made with a URL constructed from `project.optionOverrides.tscServerBaseUrl` and
 * `project.optionOverrides.tscApiRoute`. This is much slower due to fetch overhead, reading and parsing hundreds or
 * thousands of files, and typechecking. Expect this to take at least a second.
 */
export async function transpile(
    project: TypescriptProject,
    abortSignal?: AbortSignal,
    buildDirName = generateBuildDirName(),
): Promise<TranspileResult> {
    const { tscApiRoute, tscServerBaseUrl, ...options }: ts.CompilerOptions & TranspileOptions = {
        ...defaultOptionOverrides,
        ...project.optionOverrides,
    };

    const startMs = performance.now();
    console.log(
        `%c Begin transpile (noCheck = ${options.noCheck ?? false}, noEmit = ${options.noEmit ?? false}) `,
        style,
    );
    console.log("- Input files:", project.files);
    console.log("- Root files:", project.rootFilePaths);

    const request: TscRequest = {
        buildDirName,
        files: project.files.map(([filePath, text]) => [`${buildDirName}/${normalizePath("./" + filePath)}`, text]),
        rootFilePaths: project.rootFilePaths.map((filePath) => `${buildDirName}/${normalizePath(filePath)}`),
        options,
    };

    let result: TscResult;
    if (options.noCheck) {
        // Transpile on the client - very fast because it doesn't touch the filesystem
        result = tsc(request, {
            server: false,
            ts,
            currentDir: "",
            directoryExists: () => true,
            fileExists: () => false,
            readFile: () => undefined,
        });
    } else {
        const response = await fetch(tscServerBaseUrl + tscApiRoute, {
            method: "POST",
            body: JSON.stringify(request),
            headers: {
                "Content-Type": "application/json",
            },
            signal: abortSignal,
        });
        if (!response.ok) {
            throw new Error(`Transpile request failed with ${response.status}: ${response.statusText}`);
        }

        result = await response.json();
    }

    const allFiles = result.files.map(([filePath, text]): FileEntry => [stripBuildDir(filePath), text]);
    const sourceMaps = result.sourceMaps;
    const liveFilePaths = result.liveFilePaths.map(stripBuildDir);
    const diagnostics = result.diagnostics.map((diagnostic) =>
        diagnostic.filePath !== undefined
            ? { ...diagnostic, filePath: stripBuildDir(diagnostic.filePath) }
            : diagnostic,
    );

    const newFiles = allFiles.filter(([filePath]) => !project.files.find(([name]) => name === filePath));
    if (newFiles.length > 0) {
        console.log("- New files:", newFiles);
    }
    if (sourceMaps.length > 0) {
        console.log("- Source maps:", sourceMaps);
    }
    console.log("- Live files:", liveFilePaths);
    if (diagnostics.length > 0) {
        console.log("- Diagnostics:", diagnostics);
    }
    console.log(`%c End transpile after ${Math.round(performance.now() - startMs)} ms `, style);

    return { buildDirName, files: allFiles, sourceMaps, liveFilePaths, diagnostics };
}
