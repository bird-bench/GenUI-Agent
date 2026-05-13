import deepEqual from "deep-equal";
import React from "react";

export function useChanged(value: unknown): boolean {
    const ref = React.useRef(value);
    if (ref.current !== value) {
        ref.current = value;
        return true;
    }
    return false;
}

export function useControlChangeWarning(
    componentName: string,
    propName: string,
    value: {} | null | undefined,
    canBeNull = false,
): void {
    const controlled = value !== undefined;
    if (useChanged(controlled)) {
        let warning;
        if (controlled) {
            warning = `\`${componentName}\` parent changed from not controlling \`${propName}\` to controlling it, indicating a logic error.`;
        } else {
            warning = `\`${componentName}\` parent changed from controlling \`${propName}\` to not controlling it, indicating a logic error.`;
        }
        if (value === null) {
            warning += ` (Was \`${componentName}\` passed \`${propName}={null}\` instead of \`${propName}={undefined}\`?)`;
        } else if (canBeNull && value === undefined) {
            warning += ` (Was \`${componentName}\` passed \`${propName}={undefined}\` instead of \`${propName}={null}\`?)`;
        }
        console.warn(warning);
    }
}

export function useLogWhenChanged(value: unknown, name: string): void {
    if (useChanged(value)) {
        console.log(`${name} changed to`, value);
    }
}

export function usePreviousValueIfDeepEqual<T>(value: T): T {
    const ref = React.useRef<T>(value);
    if (!deepEqual(ref.current, value, { strict: true })) {
        ref.current = value;
    }
    return ref.current;
}

export function useValueRef<T>(value: T): React.RefObject<T> {
    const ref = React.useRef(value);
    ref.current = value;
    return ref;
}

/**
 * Like `React.useMemo`, but guaranteed to reevaluate only when dependencies change.
 */
export function useMemo<T>(create: () => T, deps: React.DependencyList): T {
    const ref = React.useRef<{ value: T; deps: React.DependencyList } | undefined>(undefined);
    if (ref.current === undefined) {
        ref.current = { value: create(), deps };
    } else {
        const prevDeps = ref.current.deps;
        if (deps.length !== prevDeps.length || deps.some((dep, i) => !Object.is(dep, prevDeps[i]))) {
            ref.current = { value: create(), deps };
        }
    }
    return ref.current.value;
}

/**
 * Like `React.useCallback`, but guaranteed to reevaluate only when dependencies change.
 */
export function useCallback<T extends (...args: any[]) => any>(callback: T, deps: React.DependencyList): T {
    // eslint-disable-next-line react-hooks/exhaustive-deps
    return useMemo(() => callback, deps);
}

export type AsyncResult<T> = { succeeded: true; value: T } | { succeeded: false; error: unknown };

/**
 * Turns a promise into a stateful value. Unlike a lot of similar hooks, this returns `undefined` immediately when the
 * deps change, to avoid rendering with a stale result.
 */
export function useAsyncEffect<T>(
    callback: (setCleanup: (cleanup: () => void) => void) => Promise<T>,
    deps: React.DependencyList = [],
): AsyncResult<T> | undefined {
    const [result, setResult] = React.useState<AsyncResult<T> | undefined>(undefined);

    React.useEffect(() => {
        let isMounted = true;
        let cleanup: (() => void) | undefined = undefined;

        void Promise.resolve().then(async () => {
            // I'm told this wait avoids problems caused by Strict mode running every effect twice, but I haven't seen
            // that it's necessary in React 19. Maybe it's necessary in earlier versions?
            await Promise.resolve();
            if (!isMounted) return;
            try {
                const value = await callback((c) => void (cleanup = c));
                if (!isMounted) return;
                setResult({ succeeded: true, value });
            } catch (error) {
                if (!isMounted) return;
                setResult({ succeeded: false, error });
            }
        });

        return () => {
            isMounted = false;
            cleanup?.();
        };
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, deps);

    // Return undefined immediately if the deps change
    const depsRef = React.useRef(deps);
    if (depsRef.current.length !== deps.length || depsRef.current.some((dep, i) => !Object.is(dep, deps[i]))) {
        depsRef.current = deps;
        setResult(undefined);
        return undefined;
    }

    return result;
}
