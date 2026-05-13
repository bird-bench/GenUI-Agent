import { StackFrame } from "../stack/types";

export enum RuntimeErrorSource {
    Component = "Component",
    Microtask = "Microtask",
    Macrotask = "Macrotask",
}

export interface RuntimeErrorDetails {
    source: RuntimeErrorSource | string;
    name: string;
    message: string;
    errorFrames: StackFrame[];
    componentFrames: StackFrame[];
}

export type ProcessRuntimeError = (
    source: RuntimeErrorSource | string,
    error: Error,
    componentStack: string | undefined,
) => RuntimeErrorDetails | undefined;

export enum TranspileErrorSource {
    TypescriptGuest = "TypescriptGuest",
}

export interface TranspileDiagnostic {
    filePath: string | undefined;
    line: number | undefined;
    column: number | undefined;
    message: string;
}

export interface TranspileErrorDetails {
    source: TranspileErrorSource | string;
    diagnostics: TranspileDiagnostic[];
}
