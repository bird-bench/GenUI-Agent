import { RawSourceMap, SourceMapConsumer } from "source-map-js";
import { StackFrame } from "./types";
import { normalizePath } from "../common/util";

function originalStackFrame(frame: StackFrame, sourceMaps: [string, RawSourceMap][]): StackFrame {
    const { filePath, line, column } = frame;
    if (filePath === undefined || line === undefined || column === undefined) {
        return frame;
    }
    const sourceMap = sourceMaps.find(([name]) => name === filePath)?.[1];
    if (!sourceMap) {
        return frame;
    }
    const consumer = new SourceMapConsumer(sourceMap);
    const { line: origLine, column: origColumn } = consumer.originalPositionFor({
        line: line,
        column: column - 1, // Column numbers in stack-trace-js are 0-based
    });
    return {
        filePath: normalizePath(consumer.sources[0]),
        line: origLine,
        column: origColumn + 1, // Column numbers in stack-trace-js are 0-based
        function: frame.function,
    };
}

export function originalStackFrames(frames: StackFrame[], sourceMaps: [string, RawSourceMap][]): StackFrame[] {
    return frames.map((frame) => originalStackFrame(frame, sourceMaps));
}
