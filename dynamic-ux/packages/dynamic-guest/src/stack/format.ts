import { StackFrame } from "./types";

export function formatStackFrame(frame: StackFrame): string {
    const filePath = frame.filePath ?? "unknown";
    const line = frame.line ?? "unknown";
    const column = frame.column ?? "unknown";
    const func = frame.function ?? "unknown";
    return `    at ${func} (${filePath}:${line}:${column})`;
}
