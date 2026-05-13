import { TypescriptRuntime } from "../../typescript/runtime";
import { PackageProvider } from "../../typescript/packageProvider";
import { FileEntry } from "../../typescript/types";
import { port } from "./shared";

const files: FileEntry[] = [
    ["./src/testing/test.ts", "export const x = 1;"],
    [
        "./src/testing/test2.ts",
        `
import { x } from './test'
import React from 'react'
if (false as boolean) { y; }
console.log(\"Hello from the guest\", x + 1);
`,
    ],
];

const rootFilePaths = ["src/testing/test2.ts"];

async function runTscClient() {
    const packageProvider = new PackageProvider();
    packageProvider.addPackage("react", () => import("react"));
    const { runtime } = await TypescriptRuntime.create(
        {
            files,
            rootFilePaths,
            optionOverrides: { noCheck: false, tscServerBaseUrl: `http://localhost:${port}` },
        },
        packageProvider,
    );
    runtime.require("./src/testing/test2");
}

void runTscClient();
