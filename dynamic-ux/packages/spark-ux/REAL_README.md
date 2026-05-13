# What is `spark-ux`?

A copy of the GitHub Spark template that gets built as a library that exports its UI components.

# How to use `spark-ux`

These instructions assume you're using Vite.

## Install the Tailwind Vite plugin

Edit `package.json` to add `"@tailwindcss/vite"` version 4 to `devDependencies`.

Edit `vite.config.ts`:
```ts
import tailwindcss from "@tailwindcss/vite";

// ...

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    // ...
  ],
  // ....
});
```

## Import the CSS

Add a new file `src/main.css` that looks like this:
```css
@import "@msr-cambridge-uk/spark-ux/main.css";
@source "../node_modules/@msr-cambridge-uk/spark-ux";
```

Add a new file `src/theme.css` that looks like this:
```css
@import "@msr-cambridge-uk/spark-ux/styles/theme.css";
@source "../node_modules/@msr-cambridge-uk/spark-ux";
```

In both cases, the `@source` path should be the **relative path from your `src` directory to the directory containing `spark-ux`**. If you're in a monorepo, it will probably have an extra `../../` in it.

Import both files in your `main.tsx`:
```tsx
// ... other imports ...

import "./main.css";
import "./theme.css";

createRoot(document.getElementById('root')!).render(
    // ...
);
```

(Why these wrappers are necessary: Tailwind trawls through code looking for uses of its CSS classes, and mercilessly culls every unused class for performance. When you import Tailwind CSS from another package, if that CSS is used to style components in that package, and the CSS doesn't explicitly say using `@source` where to find the components, then Tailwind needs to be told where they are.)

## Provide the package

If you're using `TypescriptGuest`, you'll need to extend the `PackageProvider`. Find the file that contains this:
```ts
export const packageProvider = new PackageProvider();
```

Add a line like this:
```ts
packageProvider.addPackage("@msr-cambridge-uk/spark-ux", () => import("@msr-cambridge-uk/spark-ux"));
```

The code passed to `TypescriptGuest` doesn't need to import the CSS files. (Only the host app needs to import them.)

## Prepare context

If you're instructing an LLM to write code that uses `spark-ux`, you can import `@msr-cambridge-uk/spark-ux/context` and use it to build a prompt.

(If you're building prompts in Python, you can get the same information from [modules.json](./generated/modules.json).)

For example, if you just want to give it all the types of the exports - which is a lot of text, but it seems to allow contemporary LLMs to use `spark-ux` effectively - you can do something like this:
```ts
import modules from "@msr-cambridge-uk/spark-ux/context";

// ... prompt code ...

const myCoolPrompt = `
# Role

[... instructions ...]

# Components

Use these components to build \`App\`:
\`\`\`ts
declare module "@msr-cambridge-uk/spark-ux" {
${modules
    .filter(({ modName }) => modName.startsWith("components/")) // Not the hooks or lib
    .map(({ types }) => types)
    .join("\n\n")}
}
\`\`\`
`;
```

The code in the `ts` block in the prompt will look like this, which tells the LLM that e.g. `Accordion` is a styled wrapper around `@radix-ui/react-accordion`'s `Root` component:
```ts
declare module "@msr-cambridge-uk/spark-ux" {
import * as AccordionPrimitive from "@radix-ui/react-accordion";
function Accordion({ ...props }: ComponentProps<typeof AccordionPrimitive.Root>): JSX.Element;
function AccordionItem({ className, ...props }: ComponentProps<typeof AccordionPrimitive.Item>): JSX.Element;
function AccordionTrigger({ className, children, ...props }: ComponentProps<typeof AccordionPrimitive.Trigger>): JSX.Element;
function AccordionContent({ className, children, ...props }: ComponentProps<typeof AccordionPrimitive.Content>): JSX.Element;
export { Accordion, AccordionItem, AccordionTrigger, AccordionContent };

import * as AlertDialogPrimitive from "@radix-ui/react-alert-dialog";
// ... ~40KB more ...
```

Each entry in `modules` contains an internal module name, the names of its exports, the contents of its `.d.ts` file, and its source code.

You will probably also want to let the LLM use the `lucide-react` package for icons. Any recent version will do.

# How to update `spark-ux`

This package's contents were last copied from this commit on 2025-08-14:
- https://github.com/github/spark-template/tree/9e2caee2e14502ab3e77cfe28ba10eb6f3f3346c

Prettier and ESLint both ignore this package to allow directly replacing files from a more lax repo.
Feel free to change `tsconfig.app.json` if needed.

If the template hasn't drifted too far, the steps should be something like this:
- Delete everything EXCEPT (with reasons given)
  - `src/App.tsx`
    - Vibe-coded demo of all the exported components; Spark's `src/App.tsx` is a placeholder
  - `src/exports.ts`
    - Module that reexports everything library-worthy
  - `src/lucide-react-dist-esm-icons-hack.d.ts`
    - Hack needed to typecheck Spark's weird `import SomeIcon from "lucide-react/dist/esm/icons/some-icon";`
  - `build-context.js`
    - This creates the `lib-context/` directory, which exports info about this library for LLM prompts
  - `package.json`
    - Need various settings to allow publishing the package; e.g. `"name"`, `"repository"`, no `"private": true`
    - Need `"exports"` to allow importing components in other packages
    - Need `"scripts"` that build as a library
    - Need `"nx"` to play nicely with the monorepo
    - We don't want all of Spark's dependencies, some of which are for later use; e.g. a lot of icons
    - We want to use the monorepo's package versions as much as possible to reduce package duplication
  - `REAL_README.md`
    - No reason, really
  - `tsconfig.*`
    - The monorepo needs a specific TS setup; i.e. one config for the app/library, one for Vite
    - Our config should be compatible with Spark's anyway; on 2025-08-14 we are using basically the same options
- Copy over everything from the Spark template repo EXCEPT
  - `src/App.tsx`
  - `package.json`
  - `package-lock.json` (because we use Yarn)
  - `tsconfig.json`
- Comment out unavailable/unused plugins in `vite.config.ts`
- Manually update `package.json` with new/changed dependencies (maybe get AI to help)
- Ensure everything in `src/*/**/*.ts` is exported from `src/exports.ts` (vibe-code this chore)
- Update `src/App.tsx` to ensure all components are demoed (vibe-code this chore)
  - Make sure to import everything from `"./exports"` to check whether `src/exports.ts` is comprehensive
- Run `yarn build` and fix whatever is broken
- Run `yarn dev` and check the demo app
- Run `yarn dev` in the `extended-examples` package to make sure it still works and looks good
- Update statements in this file tagged with "2025-08-14"

This process was last tested on 2025-08-14.

For reference, these are the unused dependencies removed from `package.json` on 2025-08-14.
Some of them should probably be used in our projects, and might be by the time you read this.
```json
{
  "dependencies": {
    "@heroicons/react": "^2.2.0", // icons
    "@phosphor-icons/react": "^2.1.7", // icons

    "@hookform/resolvers": "^4.1.3", // form validation
    "zod": "^3.25.76", // JSON specification and validation

    "@octokit/core": "^6.1.4", // call GitHub APIs
    "octokit": "^4.1.2", // call GitHub APIs

    "@tanstack/react-query": "^5.83.1", // awesome library for wrapping promises that sync client/server state
    "d3": "^7.9.0", // low-level data-driven graphics library
    "date-fns": "^3.6.0", // comprehensive library of date functions
    "framer-motion": "^12.6.2", // animation library
    "marked": "^15.0.7", // Markdown parser
  }
}
```
