export function ensureErrorInstance(origError: any): Error {
    if (origError instanceof Error) {
        return origError;
    }
    if (origError && typeof origError.name === "string" && typeof origError.message === "string") {
        const error = new Error(origError.message);
        error.name = origError.name;
        error.message = origError.message;
        error.stack = typeof origError.stack === "string" ? origError.stack : undefined;
        return error;
    }
    const error = new Error(String(origError));
    error.stack = undefined;
    return error;
}
