import React from "react";
import { TypescriptProject } from "../typescript/types";
import { TypescriptRuntime } from "../typescript/runtime";
import {
    usePreviousValueIfDeepEqual,
    useValueRef,
    useCallback,
    useControlChangeWarning,
    useAsyncEffect,
} from "../common/hooks";
import { PackageProvider } from "../typescript/packageProvider";
import { ensureErrorInstance } from "@msr-cambridge-uk/dynamic-ux-util/error";
import { TranspileAbortedError, TranspileError } from "../error/classes";
import { JavascriptGuest } from "./JavascriptGuest";
import { TranspileDiagnostic, TranspileErrorSource } from "../error/types";

type TypescriptGuestControlledProps = {
    error: Error | null;
    onError: (error: Error | null) => void;
};

type TypescriptGuestUncontrolledProps = {
    error?: undefined;
    onError?: (error: Error | null) => void;
};

type TypescriptGuestBaseProps = {
    project: TypescriptProject;
    getElement: (error: Error | null, runtime: TypescriptRuntime | null) => React.ReactNode;
    packageProvider?: PackageProvider;
};

export type TypescriptGuestProps = TypescriptGuestBaseProps &
    (TypescriptGuestControlledProps | TypescriptGuestUncontrolledProps);

const reactPackageProvider = new PackageProvider();
reactPackageProvider.addPackage("react", () => import("react"));

/**
 * A component that transpiles and runs TS projects, and renders one of its exports as a child. Think of
 * `TypescriptGuest` as `eval` but for statically typed dynamic React components.
 *
 * The two props you **must** provide are
 * - `project`: an in-memory TS project that defines the child component
 * - `getElement`: a function that returns a child element to render, presumably derived from a project export
 *
 * To give the TS code access to third-party packages besides `react`, pass in a `packageProvider` prop.
 *
 * See [README.md](https://github.com/msr-cambridge-uk/dynamic-ux/blob/main/packages/dynamic-guest/README.md) for
 * more documentation and examples.
 */
export const TypescriptGuest: React.FunctionComponent<TypescriptGuestProps> = React.memo(function TypescriptGuest(
    props: TypescriptGuestProps,
) {
    const project = usePreviousValueIfDeepEqual(props.project);
    const packageProvider = props.packageProvider ?? reactPackageProvider;

    useControlChangeWarning("TypescriptGuest", "error", props.error, true);

    const [_error, _setError] = React.useState<Error | null>(null);
    const error = props.error === undefined ? _error : props.error;

    const [runtime, setRuntime] = React.useState<TypescriptRuntime | null>(null);

    const isControlled = props.error !== undefined;
    const propsOnErrorRef = useValueRef(props.onError);

    const onError = useCallback(
        (error: Error | null) => {
            if (!isControlled) {
                _setError(error);
            }
            if (propsOnErrorRef.current) {
                propsOnErrorRef.current(error);
            } else if (error) {
                console.error(error);
            }
        },
        [isControlled, propsOnErrorRef],
    );

    const onErrorRef = useValueRef(onError);

    useAsyncEffect(
        // eslint-disable-next-line react-hooks/exhaustive-deps
        async (setCleanup) => {
            let abortController: AbortController | undefined = new AbortController();
            setCleanup(() => {
                abortController?.abort(new TranspileAbortedError());
                abortController = undefined;
            });

            let runtime: TypescriptRuntime | null = null;
            let error: Error | null = null;
            try {
                let diagnostics: TranspileDiagnostic[];
                ({ runtime, diagnostics } = await TypescriptRuntime.create(
                    project,
                    packageProvider,
                    abortController?.signal,
                ));
                if (abortController?.signal?.aborted) {
                    throw new TranspileAbortedError();
                }
                error =
                    diagnostics.length > 0
                        ? new TranspileError({ source: TranspileErrorSource.TypescriptGuest, diagnostics })
                        : null;
            } catch (origError) {
                if (origError instanceof TranspileAbortedError) {
                    console.warn(origError);
                    return;
                }
                error = ensureErrorInstance(origError);
            } finally {
                abortController = undefined;
            }

            setRuntime(runtime);
            onErrorRef.current(error);
        },
        [project, packageProvider, onErrorRef],
    );

    return <JavascriptGuest getElement={props.getElement} runtime={runtime} error={error} onError={onError} />;
});
