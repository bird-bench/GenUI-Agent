import { Exports, FileEntry, SourceMapEntry, TypescriptProject } from "./types";
import { PackageProvider } from "./packageProvider";
import { reactStackBottom, stackBottomSuffix } from "../stack/bottom";
import { StackFrame } from "../stack/types";
import { getParentPath, isTsModule, normalizePath, stripModuleExtension } from "../common/util";
import { parseComponentStack, parseErrorStack } from "../stack/parse";
import { originalStackFrames } from "../stack/sourceMap";
import { evalModule, getEvalModuleLineOffset } from "./evalModule";
import { ProcessRuntimeError, TranspileDiagnostic } from "../error/types";
import { stripBuildDir, transpile } from "./transpile";
import { findAllImports } from "./findAllImports";

/**
 * Represents a Javascript runtime environment.
 */
export interface JavascriptRuntime {
    /**
     * Parses an error and determines whether it was caused by this runtime; returns `undefined` if it wasn't.
     */
    processRuntimeError: ProcessRuntimeError;
}

/**
 * Represents the runtime environment of an in-memory Typescript project. Keeps track of project files, source maps,
 * runtime modules, and imported third-party modules. Client code should mostly just call `create` to transpile a
 * project, and then call `require` as needed to import runtime modules.
 */
export class TypescriptRuntime implements JavascriptRuntime {
    /** Mapping of normalized file paths (e.g. "v1/util.js") to exports. */
    private modules = new Map<string, Exports>();
    /** Mapping of module ids (e.g. "@mui/material") to exports. */
    private imports = new Map<string, Exports>();

    constructor(
        /**
         * The name of the build directory. `processRuntimeError` will blame this runtime (i.e. not return `undefined`)
         * for any error in which the build directory name appears in a stack frame.
         */
        private buildDirName: string,
        /**
         * Pairs of normalized file paths (e.g. "v1/util.ts") and their contents. Includes source and transpiled files.
         */
        public files: FileEntry[],
        /**
         * Pairs of normalized file paths *including the build directory* (e.g. "$a23o9rdk/v1/util.js") and their source
         * maps. Includes only source maps for transpiled files.
         */
        private sourceMaps: SourceMapEntry[],
        private packageProvider: PackageProvider,
    ) {}

    /**
     * Creates a runtime by transpiling `project` and loading all of its referenced third-party imports. Returns the
     * runtime, transpile diagnostics, and live file paths (i.e. those the transpiler actually used as sources).
     *
     * See {@link transpile} for transpilation details.
     */
    static async create(
        project: TypescriptProject,
        packageProvider: PackageProvider,
        abortSignal?: AbortSignal,
    ): Promise<{ runtime: TypescriptRuntime; diagnostics: TranspileDiagnostic[]; liveFilePaths: string[] }> {
        const { buildDirName, files, sourceMaps, diagnostics, liveFilePaths } = await transpile(project, abortSignal);
        const runtime = new TypescriptRuntime(buildDirName, files, sourceMaps, packageProvider);
        await runtime.loadImports(diagnostics);
        return { runtime, diagnostics, liveFilePaths };
    }

    /**
     * Extends the runtime by transpiling a project *extension*, updating its files (source and transpiled) and source
     * maps, and loading any newly referenced third-party imports.
     *
     * This will throw if the project extension contains any files that already exist in the runtime (source or
     * transpiled).
     */
    async extend(
        extension: TypescriptProject,
        abortSignal?: AbortSignal,
    ): Promise<{ diagnostics: TranspileDiagnostic[]; liveFilePaths: string[] }> {
        const existingFilePaths = new Set(this.files.map(([filePath]) => filePath));
        for (const [filePath] of extension.files) {
            if (existingFilePaths.has(filePath)) {
                throw new Error("Cannot extend runtime with a source file that already exists: " + filePath);
            }
        }

        const { files, sourceMaps, diagnostics, liveFilePaths } = await transpile(
            {
                files: [...this.files, ...extension.files],
                rootFilePaths: extension.rootFilePaths,
                optionOverrides: extension.optionOverrides,
            },
            abortSignal,
            this.buildDirName,
        );

        const newFiles = files.filter(([filePath]) => !existingFilePaths.has(filePath));
        await this.loadImports(diagnostics, newFiles);

        this.files = [...this.files, ...newFiles];

        const existingSourceMapPaths = new Set(this.sourceMaps.map(([filePath]) => filePath));
        this.sourceMaps = [
            ...this.sourceMaps,
            ...sourceMaps.filter(([filePath]) => !existingSourceMapPaths.has(filePath)),
        ];

        return { diagnostics, liveFilePaths };
    }

    /**
     * Deletes any files, source maps and runtime modules with the same name as the given files; i.e. the extensions are
     * stripped from each before comparison.
     */
    deleteModules(idsOrFilePaths: string[]) {
        const modulePaths = new Set(
            idsOrFilePaths.map((idOrFilePath) => stripModuleExtension(normalizePath(idOrFilePath))),
        );

        this.files = this.files.filter(([filePath]) => !modulePaths.has(stripModuleExtension(filePath)));

        this.sourceMaps = this.sourceMaps.filter(
            ([filePath]) => !modulePaths.has(stripModuleExtension(stripBuildDir(filePath))),
        );

        for (const id of this.modules.keys()) {
            if (modulePaths.has(stripModuleExtension(id))) {
                this.modules.delete(id);
            }
        }
    }

    private async loadImports(diagnostics: TranspileDiagnostic[], files = this.files): Promise<void> {
        const successIds = new Set<string>();
        const failureIds = new Set<string>();

        for (const [filePath, text] of files) {
            if (!isTsModule(filePath)) {
                continue;
            }
            for (const [id, fileLoc] of findAllImports(filePath, text)) {
                if (id.startsWith(".")) {
                    continue;
                }
                if (this.imports.has(id)) {
                    continue;
                }
                const exports = await this.packageProvider.import(id);
                if (exports) {
                    successIds.add(id);
                    this.imports.set(id, exports);
                    continue;
                }
                failureIds.add(id);
                // Make sure any unprovided packages are reported in diagnostics (TSC won't create a diagnostic if
                // noCheck is true, or if the package is on the filesystem but not provided by the package provider)
                const messagePrefix = `Cannot find module '${id}'`;
                if (!diagnostics.some((d) => d.filePath === filePath && d.message.startsWith(messagePrefix))) {
                    diagnostics.push({
                        filePath,
                        ...fileLoc,
                        message: `${messagePrefix} or its corresponding type declarations.`,
                    });
                }
            }
        }

        if (successIds.size > 0) {
            console.log("Runtime loaded imports:", Array.from(successIds));
        }
        if (failureIds.size > 0) {
            console.warn("Runtime failed to load imports (see diagnostics):", Array.from(failureIds));
        }
    }

    private resolveModule(modulePath: string): FileEntry | undefined {
        for (const extension of ["js", "jsx", "mjs", "cjs"]) {
            const fp = `${modulePath}.${extension}`;
            const file = this.files.find(([filePath]) => filePath === fp);
            if (file) return file;
        }
        return undefined;
    }

    /**
     * Imports a module by its id or file path, relative to the project root. Evaluates modules on demand.
     *
     * If `idOrFilePath` doesn't start with a dot, it's treated as the verbatim id of a third-party module.
     *
     * Otherwise, the path is normalized and the extension is stripped, and then resolved to a JS file (.js, .jsx, .mjs,
     * .cjs) in the project. The JS file is evaluated if necessary, and its exports are returned.
     *
     * The specified module may recursively require other modules in the project. Cyclic requires will not create an
     * infinite loop, but may cause some exports to be `undefined`.
     */
    require(idOrFilePath: string): Exports {
        return this.createRelativeRequire(".")(idOrFilePath);
    }

    private createRelativeRequire(fromDir: string) {
        const self = this;
        return function TypescriptRuntime_require(idOrFilePath: string): Exports {
            if (!idOrFilePath.startsWith(".")) {
                const exports = self.imports.get(idOrFilePath);
                if (!exports) {
                    throw new Error(`Cannot find package ${JSON.stringify(idOrFilePath)}`);
                }
                return exports;
            }

            const modulePath = stripModuleExtension(normalizePath(`${fromDir}/${idOrFilePath}`));
            return self.evalModule(modulePath);
        };
    }

    private evalModule(modulePath: string) {
        const file = this.resolveModule(modulePath);
        if (!file) {
            throw new Error(`Cannot find module ${JSON.stringify(modulePath)}`);
        }

        const [filePath, text] = file;

        let exports = this.modules.get(filePath);
        if (exports) {
            return exports;
        }

        exports = {};
        this.modules.set(filePath, exports);
        const moduleFunc = evalModule(`eval${stackBottomSuffix}`, text);
        moduleFunc({ exports }, exports, this.createRelativeRequire(getParentPath(filePath)));
        return exports;
    }

    private getOffsetLine(frame: StackFrame): number | undefined {
        if (frame.line !== undefined) {
            if (frame.filePath !== undefined && frame.filePath.includes(this.buildDirName)) {
                return frame.line - getEvalModuleLineOffset();
            }
            return frame.line;
        }
        return undefined;
    }

    private offsetStackFrames(frames: StackFrame[]) {
        return frames.map((frame) => {
            if (frame.filePath !== undefined && frame.filePath.includes(this.buildDirName)) {
                return { ...frame, line: this.getOffsetLine(frame) };
            }
            return frame;
        });
    }

    private isOwnFrame = (frame: StackFrame) => {
        return (
            (frame.function !== undefined && frame.function.includes(stackBottomSuffix)) ||
            (frame.filePath !== undefined && frame.filePath.includes(this.buildDirName))
        );
    };

    private fixModuleName(funcName: string): string | undefined {
        if (!funcName.includes(stackBottomSuffix)) {
            return funcName;
        }
        return funcName.replaceAll(stackBottomSuffix, "");
    }

    private fixFramesForOutput(frames: StackFrame[]) {
        // Remove frames below React's stack bottom
        const reactBottom = frames.findIndex((frame) => frame.function === reactStackBottom);
        frames = reactBottom >= 0 ? frames.slice(0, reactBottom) : frames;

        // Remove frames below the last dynamic-guest stack frame
        let bottom = frames.findLastIndex(this.isOwnFrame);
        // Actually, remove the error boundary, too
        if (bottom >= 0 && !frames[bottom].function?.startsWith("JavascriptGuest")) {
            bottom += 1;
        }
        frames = bottom >= 0 ? frames.slice(0, bottom) : frames;

        // Remove TypescriptRuntime frames from `require` calls
        frames = frames.filter((frame) => frame.function?.startsWith("TypescriptRuntime"));

        // Remove the build directory from the file paths
        return frames.map((frame) => {
            const filePath = frame.filePath !== undefined ? stripBuildDir(frame.filePath) : undefined;
            const func = frame.function !== undefined ? this.fixModuleName(frame.function) : undefined;
            return { ...frame, filePath, function: func };
        });
    }

    processRuntimeError: ProcessRuntimeError = (source, error, componentStack) => {
        const errorFrames = originalStackFrames(this.offsetStackFrames(parseErrorStack(error)), this.sourceMaps);
        const componentFrames =
            componentStack !== undefined
                ? originalStackFrames(this.offsetStackFrames(parseComponentStack(componentStack)), this.sourceMaps)
                : [];
        if (errorFrames.some(this.isOwnFrame) || componentFrames.some(this.isOwnFrame)) {
            return {
                source,
                name: error.name,
                message: error.message,
                errorFrames: this.fixFramesForOutput(errorFrames),
                componentFrames: this.fixFramesForOutput(componentFrames),
            };
        }
        return undefined;
    };
}
