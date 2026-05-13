import ErrorStackParser from "error-stack-parser";
import { StackFrame } from "./types";
import { normalizePath } from "../common/util";

export function parseErrorStack(error: Error): StackFrame[] {
    return ErrorStackParser.parse(error).map((frame) => ({
        filePath: frame.fileName !== undefined ? normalizePath(frame.fileName) : undefined,
        line: frame.lineNumber,
        column: frame.columnNumber,
        function: frame.functionName,
    }));
}

export function parseComponentStack(stack: string): StackFrame[] {
    return parseErrorStack({ name: "Error", message: "Error:", stack });
}
