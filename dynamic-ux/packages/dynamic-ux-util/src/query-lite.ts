import React from "react";

class CancelQueryLiteError extends Error {}

export type QueryLiteParams = {
    /** Pass this to functions that test it; e.g. `fetch`. */
    signal: AbortSignal;
};

export type QueryLiteResult<T extends {}> = {
    /** Cancels the query if it's loading, and reverts its result back to the last success or failure (if any). */
    cancel: () => void;
} & (
    | { kind: "Loading"; value: undefined; error: undefined }
    | { kind: "Loading" | "Success"; value: T; error: undefined }
    | { kind: "Loading" | "Failure"; value: undefined; error: unknown }
);

const noop = () => {};

const initialResult: QueryLiteResult<never> = { kind: "Loading", cancel: noop, value: undefined, error: undefined };

function revertedResult<T extends {}>(result: QueryLiteResult<T>): QueryLiteResult<T> {
    if (result.value !== undefined) {
        return { kind: "Success", cancel: noop, value: result.value, error: undefined };
    }
    if (result.error !== undefined) {
        return { kind: "Failure", cancel: noop, value: undefined, error: result.error };
    }
    return { kind: "Loading", cancel: noop, value: undefined, error: undefined };
}

/**
 * Runs a reactive query: `query` is called whenever `deps` change, and its return value is stored in a state variable
 * and returned. Inspired by React Query's `useQuery`, but much simpler: no caching, no retries, no refetching, etc. But
 * it has two important extra features: canceling a query doesn't require knowing the query key (i.e. dependencies), and
 * rerunning a query cancels the last query if it's still running.
 */
export function useQueryLite<T extends {}>(
    query: (params: QueryLiteParams) => Promise<T>,
    deps: React.DependencyList = [],
): QueryLiteResult<T> {
    const [result, setResult] = React.useState<QueryLiteResult<T>>(initialResult);

    React.useEffect(() => {
        let isRunning = true;
        const controller = new AbortController();

        const abort = () => {
            if (!isRunning) return;
            isRunning = false;
            controller.abort(new CancelQueryLiteError());
        };

        void Promise.resolve().then(async () => {
            // I'm told this wait avoids problems caused by Strict mode running every effect twice, but I haven't seen
            // that it's necessary in React 19. Maybe it's necessary in earlier versions?
            await Promise.resolve();
            if (!isRunning) return;

            setResult((prev) => ({
                ...prev,
                kind: "Loading",
                cancel: () => {
                    abort();
                    setResult(revertedResult(prev));
                },
            }));

            try {
                const value = await query({ signal: controller.signal });
                if (!isRunning) return;
                setResult({ kind: "Success", cancel: noop, value, error: undefined });
            } catch (error: unknown) {
                if (error instanceof CancelQueryLiteError) console.warn("Query canceled");
                if (!isRunning) return;
                setResult({ kind: "Failure", cancel: noop, value: undefined, error });
            } finally {
                isRunning = false;
            }
        });

        return abort;
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, deps);

    return result;
}
