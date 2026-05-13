import { formatStackFrame } from "../stack/format";
import { RuntimeErrorDetails, TranspileDiagnostic } from "./types";

export function indent(text: string, spaces: number): string {
    const indent = " ".repeat(spaces);
    return text
        .split("\n")
        .map((line) => `${indent}${line}`)
        .join("\n");
}

export function formatRuntimeErrorDetails(details: RuntimeErrorDetails): string {
    let result = `${details.name}: ${details.message}\n${details.errorFrames.map(formatStackFrame).join("\n")}`;
    if (details.componentFrames.length > 0) {
        result += `\n\nComponent stack:\n${details.componentFrames.map(formatStackFrame).join("\n")}`;
    }
    return result;
}

export function formatTranspileDiagnostic(diagnostic: TranspileDiagnostic): string {
    const prefix =
        diagnostic.filePath !== undefined
            ? `At ${diagnostic.filePath}:${diagnostic.line}:${diagnostic.column}:\n`
            : "At unknown:\n";
    return prefix + indent(diagnostic.message, 2);
}
