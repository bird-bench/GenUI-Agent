export interface StackFrame {
    filePath: string | undefined;
    line: number | undefined;
    column: number | undefined;
    function: string | undefined;
}
