import { Exports } from "./types";

let evalModuleLineOffset: number | undefined = undefined;

export function getEvalModuleLineOffset(): number {
    return evalModuleLineOffset ?? 3;
}

export function evalModule(
    funcName: string,
    text: string,
): (module: { exports: Exports }, exports: Exports, require: (id: string) => any) => void {
    // eslint-disable-next-line @typescript-eslint/no-implied-eval
    const createModule = new Function(
        `\
return function ${funcName}(module, exports, require) {
${text}
};`,
    );
    if (evalModuleLineOffset === undefined) {
        const createModuleText = createModule.toString();
        const prefix = /^.*require\s*\)\s*{\s*/s.exec(createModuleText);
        if (prefix) {
            evalModuleLineOffset = prefix[0].split("\n").length - 1;
        }
    }
    return createModule();
}
