import fs from "fs";
import path from "path";
import ts from "typescript";
import { LRUCache } from "lru-cache";
import { TscServerOptions } from "./options";
import { tsc, TscHost, TscRequest } from "../typescript/tsc";

const statCacheMaxSize = 50000;
const readFileCacheMaxSize = 5000;

let statCacheMisses = 0;
let statCacheTotal = 0;
let readFileCacheMisses = 0;
let readFileCacheTotal = 0;

const statCache = new LRUCache({
    max: statCacheMaxSize,
    memoMethod: (filePath: string) => {
        statCacheMisses++;
        if (!fs.existsSync(filePath)) {
            return { isDirectory: false, isFile: false };
        }
        const stat = fs.statSync(filePath);
        return { isDirectory: stat.isDirectory(), isFile: stat.isFile() };
    },
});

const readError = Symbol("readError");

const readFileCache = new LRUCache({
    max: readFileCacheMaxSize,
    memoMethod: (filePath: string) => {
        readFileCacheMisses++;
        try {
            return fs.readFileSync(filePath, "utf8");
        } catch (error) {
            console.error(`Error reading file ${filePath}:`, error);
            return readError;
        }
    },
});

function directoryExists(filePath: string): boolean {
    statCacheTotal++;
    return statCache.memo(path.normalize(filePath)).isDirectory;
}

function fileExists(filePath: string): boolean {
    statCacheTotal++;
    return statCache.memo(path.normalize(filePath)).isFile;
}

function readFile(filePath: string): string | undefined {
    readFileCacheTotal++;
    const text = readFileCache.memo(path.normalize(filePath));
    return text === readError ? undefined : text;
}

export async function tscWorker([body, { typescriptModulePath, currentDir }]: [
    body: TscRequest,
    options: Omit<TscServerOptions, "tscApiRoute" | "jsonSizeLimit">,
]) {
    const tscHost: TscHost = {
        server: true,
        ts: typescriptModulePath === undefined ? ts : await import(typescriptModulePath),
        currentDir,
        directoryExists,
        fileExists,
        readFile,
    };
    const result = tsc(body, tscHost);
    return {
        ...result,
        stats: {
            ...result.stats,
            statCache: {
                size: statCache.size,
                missPercent: Math.round((statCacheMisses / statCacheTotal) * 1000) / 10,
            },
            readFileCache: {
                size: readFileCache.size,
                missPercent: Math.round((readFileCacheMisses / readFileCacheTotal) * 1000) / 10,
            },
        },
    };
}
