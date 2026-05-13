# What is `@msr-cambridge-uk/dynamic-guest`?

It's like `eval`, but for React components written in TypeScript.

The main use-case is hosting AI-generated React components, where the process of generation may include self-correction loops.

The main export is `TypescriptGuest`, a React component that receives, as a prop, code that defines a component. Whenever the code changes, `TypescriptGuest` evaluates the code and renders the component as a child.

The main value in `TypescriptGuest` is in what it does beyond eval and rendering:

- Transpiles TS code to JS
- Allows TS code to be given as an in-memory project with multiple files (to support complex components, up to whole apps)
- Provides a way for TS code to import third-party packages
- Catches transpile errors, errors during eval, component errors, and errors thrown in promises and event handlers
- Routes errors to the correct component and rewrites the stack traces to point to the original TS code
- Optionally does typechecking when transpiling
    - Typechecking is async and multi-threaded, and uses third-party package types
    - Typechecking requires running a server, which in a dev environment is easy (see below)

# Setup

Prerequisites:

- React >= 18
- Typescript >= 5

## Vite setup

If you're using Vite as a bundler, you might need to work around the `typescript` package throwing an error by referring to `process.versions.pnp`. (It really shouldn't when running in a browser, but alas.)

```ts
// vite.config.ts

// ...

export default defineConfig({
    // ...

    // Needed because the `typescript` package (even when running in the browser) refers to process.versions.pnp
    define: {
        process: { versions: {} },
    },

    // ...
});
```

## Webpack setup

If you're using Webpack as a bundler, you'll need to disable the whole-page overlays it displays for compiler warnings and unhandled runtime errors. In the `devServer` section of the config, add a `client.overlay` property.

```js
// webpack.config.mjs

// ...

export default {
    // ...

    devServer: {
        // ...

        client: {
            overlay: {
                errors: true,
                warnings: false, // `typescript` package causes benign "the request of a dependency is an expression" overlay
                runtimeErrors: false, // `TypescriptGuest` handles guest code errors; don't need Webpack also covering the whole page
            },
        },

        // ...
    },

    // ...
};
```

# `TypescriptGuest` use

The two props you **must** provide are

- `project`: an in-memory TS project that defines the child component
- `getElement`: a function that returns the child element to render, presumably derived from a project export

A minimal example of use:

```tsx
const project = React.useMemo(
    (): TypescriptProject => ({
        files: [["Guest.tsx", "import React from 'react'; export const Guest = () => <p>Hi</p>;"]],
        rootFilePaths: ["Guest.tsx"],
    }),
    [],
);

const getElement = React.useCallback((error: Error | null, runtime: TypescriptRuntime | null) => {
    if (error) return <pre>{formatError(error)}</pre>;
    if (!runtime) return <p>Transpiling...</p>; // or `return undefined` to display nothing
    const { Guest } = runtime.require("./Guest");
    return <Guest />;
}, []);

return <TypescriptGuest project={project} getElement={getElement} />;
```

Whenever the `project` prop's contents change, `TypescriptGuest` transpiles it to produce a `runtime`.

`TypescriptGuest` keeps `error` and `runtime` in React state, which it passes to `getElement` whenever one of them changes. Therefore, it calls `getElement`

- When first rendered, with `error === null` and `runtime === null`
- After transpiling is done, with `runtime !== null`, and `error !== null` if there were transpile errors
- After it catches a runtime error, with `error !== null`
    - This includes when `getElement` itself throws, so check for `error` first and make rendering in error states simple
    - If in an error state, don't call `runtime.require` to get the guest component as usual, which is likely to cause an infinite rendering loop

Note that if `TypescriptGuest` catches an error caused by TS code, **it stays in an error state**. Getting it out of an error state can be done in two ways:

- Changing `project`, which causes it to eventually replace the `error` state with `null` or a transpile error
- Using `TypescriptGuest` as a controlled component (see below)

If you want something like `TypescriptGuest` but need finer control over transpiling, use `JavascriptGuest`, for which both `error` and `runtime` are required props.

## Third-party packages

To give the TS code access to a third-party package besides `react` (which it gets by default):

1. Add the package to `"dependencies"` in `package.json`
2. Create and pass a `PackageProvider` to `TypescriptGuest`

For example, you might want to provide the `@mui/material` UI library (which current LLMs are quite good at using) and `react-leaflet` to render live map components. First, add the packages to `package.json`. Then create a `packages.ts` module that looks like this:

```ts
// packages.ts

import { addMuiIconsMaterialPackage, addMuiMaterialPackage, PackageProvider } from "@msr-cambridge-uk/dynamic-guest";

export const packageProvider = new PackageProvider();
packageProvider.addPackage("react", () => import("react"));
packageProvider.addPackage("@emotion/css", () => import("@emotion/css"));
addMuiIconsMaterialPackage(packageProvider);
addMuiMaterialPackage(packageProvider);
packageProvider.addPackage("leaflet", () => import("leaflet"));
packageProvider.addPackage("leaflet/dist/leaflet.css", () => import("leaflet/dist/leaflet.css"));
packageProvider.addPackage("react-leaflet", () => import("react-leaflet"));
```

Then pass the exported `packageProvider` to `TypescriptGuest` as a prop.

The `addMuiMaterialPackage` and `addMuiIconsMaterialPackage` functions ensure that all of `@mui/material`'s subpackages - such as `@mui/material/Button` - are provided. (There are thousands.)

If using this for AI-generated code, you will need to include which packages are available in the prompt. This is good way to get the package versions (put this in `packages.ts` as well to make it easy to keep in sync):

```ts
export async function getPackageDependencies() {
    return {
        "@emotion/css": (await import("@emotion/css/package.json")).version,
        "@mui/icons-material": (await import("@mui/icons-material/package.json")).version,
        "@mui/material": (await import("@mui/material/package.json")).version,
        react: (await import("react/package.json")).version,
        "react-leaflet": (await import("./path/to/your/package.json")).dependencies["react-leaflet"], // react-leaflet doesn't export package.json
    };
}
```

You might also want to include some notes in the prompt.

```ts
export const packageNotes = {
    // Common mistake made by o3-mini (and apparently humans according to online searches)
    "react-leaflet": "Remember to import `MapContainer`, not `Map`.",
    // Gemini 2.5 does a workaround that applies to certain build setups; in ours it throws an error
    // o3-mini seems to need to be told to import the style sheet
    leaflet:
        'Do NOT do the workaround for the default marker icon issue. Make sure to import `"leaflet/dist/leaflet.css"`.',
} as const;
```

## Self-correction loops

The fact that `TypescriptGuest` transpiles `project` whenever it changes makes it fairly easy to implement a self-correction loop.

```tsx
import { useState } from "React";
import { RuntimeError, TranspileError, TypescriptProject, formatError } from "@msr-cambridge-uk/dynamic-guest";

function MySelfCorrectingComponent() {
    const [project, setProject] = useState<TypescriptProject>();

    // ...

    const submitPrompt = React.useCallback(
        async (prompt: string) => {
            try {
                // Send the prompt and current code to the LLM
                setProject(await makeLLMCallAndAssembleProject(prompt, project));
            } catch (error) {
                // ...
            }
        },
        [project],
    );

    const onError = React.useCallback(
        (error: Error | null) => {
            if (error instanceof RuntimeError || error instanceof TranspileError) {
                submitPrompt(`Fix this error:\n\n${formatError(error)}`);
            } else if (error) {
                console.error("Unhandled error:", error);
            }
        },
        [submitPrompt],
    );

    return (
        /* ... */
        <TypescriptGuest project={project} getElement={getElement} onError={onError} />
        /* ... */
    );
}
```

## Synthesizing and clearing errors

To allow manually putting `TypescriptGuest` into an error state, or clearing the error state without changing `project` to fix the error, use it as a controlled component by providing both `error` and `onError`. (This is similar to how you can control an `input` component by providing both `value` and `onChange`.) The `error` prop will be passed as-is to `getElement`. It should be stored in React state. The `onError` prop should set that React state.

Then, to synthesize or clear an error, simply set the `error` state to the synthesized error or `null`.

# Typechecking

Enabling typechecking during the TS -> JS transpile requires two things:

1. Passing `noCheck: false` in `project.optionOverrides`
    - This causes `TypescriptGuest` (via `TypescriptRuntime` which calls `transpile`) to send a request to a typechecking server to transpile instead of doing it in-proc
2. Running a typechecking server

(Typechecking can't feasibly be done in-proc. Typechecking a small React project requires reading and parsing hundreds or thousands of `.d.ts` files, none of which are typically bundled.)

This README will focus only on running the typechecking server in a dev environment.

## Typechecking setup: Vite

Edit your app's `vite.config.ts` to add the Vite `dynamicGuest` plugin, which adds a `/tsc` route to the Vite dev server.

```ts
// vite.config.ts

import { dynamicGuest } from "@msr-cambridge-uk/dynamic-guest/vite";

// ...

export default defineConfig({
    // ...

    plugins: [/* ... other plugins ..., */ dynamicGuest({ currentDir: __dirname })],

    // ...
});
```

The `currentDir` option is used to tell the TS compiler which directory to start in when resolving modules. It should be your project's root directory.

## Typechecking setup: Webpack

Edit the app's Webpack config to add a `devServer.setupMiddlewares` function:

```js
// webpack.config.mjs

import { dynamicGuestMiddleware, defaultTscApiRoute } from "@msr-cambridge-uk/dynamic-guest/middleware";

// ...

export default {
    // ...

    devServer: {
        // ...

        setupMiddlewares: (middlewares, devServer) => {
            devServer.app.use(defaultTscApiRoute, dynamicGuestMiddleware({ currentDir: __dirname }));
            return middlewares;
        },

        // ...
    },

    // ...
};
```

The `currentDir` option is used to tell the TS compiler which directory to start in when resolving modules. It should be your project's root directory.
