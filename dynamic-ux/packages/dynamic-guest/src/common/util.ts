export function normalizePath(filePath: string): string {
    const segments = filePath.replace(/\\/g, "/").split("/");
    const normalized = [];
    for (const segment of segments) {
        if (segment.length === 0) {
            // Ignore repeated slashes
        } else if (/^\.+$/.test(segment)) {
            for (let i = 1; i < segment.length; i++) {
                normalized.pop();
            }
        } else {
            normalized.push(segment);
        }
    }
    return normalized.join("/");
}

export function getParentPath(filePath: string): string {
    const lastSlash = filePath.lastIndexOf("/");
    return lastSlash < 0 ? "." : filePath.slice(0, lastSlash);
}

const tsModuleExtensions = [".d.ts", ".ts", ".tsx", ".mts", ".cts"];
const jsModuleExtensions = [".js", ".jsx", ".mjs", ".cjs"];
const moduleExtensions = [...tsModuleExtensions, ...jsModuleExtensions];

export function isTsModule(filePath: string): boolean {
    return tsModuleExtensions.some((ext) => filePath.endsWith(ext));
}

export function stripModuleExtension(filePath: string): string {
    for (const moduleExtension of moduleExtensions) {
        if (filePath.endsWith(moduleExtension)) {
            return filePath.slice(0, -moduleExtension.length);
        }
    }
    return filePath;
}
