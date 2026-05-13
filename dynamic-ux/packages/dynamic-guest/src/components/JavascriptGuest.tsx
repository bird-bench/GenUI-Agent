import React from "react";
import { JavascriptGuestErrorBoundary } from "./JavascriptGuestErrorBoundary";
import { useCallback, useMemo, useValueRef } from "../common/hooks";
import { stackBottomSuffix } from "../stack/bottom";
import { ensureErrorInstance } from "@msr-cambridge-uk/dynamic-ux-util/error";
import { RuntimeErrorSource } from "../error/types";
import { RuntimeError } from "../error/classes";
import { JavascriptRuntime } from "../typescript/runtime";

export interface JavascriptGuestProps<Runtime extends JavascriptRuntime> {
    runtime: Runtime | null;
    error: Error | null;
    getElement: (error: Error | null, runtime: Runtime | null) => React.ReactNode;
    onError: (error: Error | null) => void;
}

let JavascriptGuest = function JavascriptGuest<Runtime extends JavascriptRuntime>({
    getElement,
    runtime,
    error,
    onError,
}: JavascriptGuestProps<Runtime>) {
    const runtimeRef = useValueRef(runtime);
    const onErrorRef = useValueRef(onError);
    const errorListener = useCallback(
        (source: RuntimeErrorSource, origError: unknown, componentStack: string | undefined) => {
            const knownToBeBlamed = source === RuntimeErrorSource.Component;
            if (!runtimeRef.current && !knownToBeBlamed) {
                // This will go nowhere, so might as well exit early
                return false;
            }
            const error = ensureErrorInstance(origError);
            const info = runtimeRef.current?.processRuntimeError(source, error, componentStack);
            if (info === undefined && !knownToBeBlamed) {
                return false;
            }
            onErrorRef.current(info ? new RuntimeError(info) : error);
            return info !== undefined;
        },
        [runtimeRef, onErrorRef],
    );

    React.useLayoutEffect(() => {
        const listener = (event: PromiseRejectionEvent | ErrorEvent) => {
            const error = "reason" in event ? event.reason : event.error;
            const source = "reason" in event ? RuntimeErrorSource.Microtask : RuntimeErrorSource.Macrotask;
            if (errorListener(source, error, undefined)) {
                event.preventDefault();
            }
        };
        window.addEventListener("unhandledrejection", listener);
        window.addEventListener("error", listener);
        return () => {
            window.removeEventListener("unhandledrejection", listener);
            window.removeEventListener("error", listener);
        };
    }, [errorListener]);

    const boundaryKeyRef = React.useRef(0);
    const hasBoundaryErrorRef = React.useRef(false);

    const onBoundaryError = useCallback(
        (error: unknown, errorInfo: React.ErrorInfo) => {
            hasBoundaryErrorRef.current = true;
            errorListener(RuntimeErrorSource.Component, error, errorInfo.componentStack ?? undefined);
        },
        [errorListener],
    );

    const element = useMemo(() => {
        try {
            if (hasBoundaryErrorRef.current) {
                // Assume the component returned by getElement should replace the error boundary's content, so reset the boundary
                boundaryKeyRef.current += 1;
                hasBoundaryErrorRef.current = false;
            }
            return getElement(error, runtime);
        } catch (error) {
            // Calling onError can update the parent component, which React complains about, so delay the call
            setTimeout(() => {
                errorListener(RuntimeErrorSource.Component, error, undefined);
            });
            return undefined;
        }
    }, [error, errorListener, getElement, runtime]);

    if (element !== undefined) {
        return (
            <JavascriptGuestErrorBoundary key={boundaryKeyRef.current} onError={onBoundaryError}>
                <JavascriptGuestStackBottom>{element}</JavascriptGuestStackBottom>
            </JavascriptGuestErrorBoundary>
        );
    }

    return undefined;
};

JavascriptGuest = React.memo(JavascriptGuest) as typeof JavascriptGuest;

export { JavascriptGuest };

// eslint-disable-next-line @typescript-eslint/no-implied-eval
const JavascriptGuestStackBottom: (props: { children: React.ReactNode }) => React.ReactNode = new Function(
    "React",
    `\
return React.memo(function JavascriptGuest${stackBottomSuffix}(props) {
    return props.children;
});`,
)(React);
