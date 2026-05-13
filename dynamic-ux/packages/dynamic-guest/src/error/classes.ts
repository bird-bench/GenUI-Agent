import { RuntimeErrorDetails, TranspileErrorDetails } from "./types";
import { formatRuntimeErrorDetails, formatTranspileDiagnostic, indent } from "./format";

/**
 * Represents an error that was positively identified as having been thrown by guest code, by examining the stack trace.
 * The `details` property contains the error source, source-mapped stack frames, and component frames (if applicable).
 *
 * The `stack` property also includes formatted component stack frames.
 */
export class RuntimeError extends Error {
    constructor(public details: RuntimeErrorDetails) {
        super(details.message);
        this.name = "RuntimeError";
        this.stack = formatRuntimeErrorDetails(details);
    }
}

/**
 * Represents one or more errors emitted by a transpiler. The diagnostics themselves are in the `details` property.
 *
 * Note that the `stack` property is `undefined`. Use `formatError` to format the error for display.
 */
export class TranspileError extends Error {
    constructor(public details: TranspileErrorDetails) {
        super("Transpile error");
        this.name = "TranspileError";
        this.stack = undefined;
    }
}

export class TranspileAbortedError extends Error {
    constructor() {
        super("Transpile aborted");
        this.name = "TranspileAbortedError";
    }
}

/**
 * Formats an error for text display. Knows how to format a `TranspileError`.
 */
export function formatError(error: Error): string {
    if (error instanceof TranspileError) {
        return `Transpile errors:\n${indent(error.details.diagnostics.map(formatTranspileDiagnostic).join("\n"), 2)}`;
    }
    const parts: string[] = [];
    if (!error.stack?.includes(error.message)) {
        parts.push(`${error.name}: ${error.message}`);
    }
    if (error.stack !== undefined) {
        parts.push(error.stack);
    }
    return parts.join("\n");
}
