import { distance } from "fastest-levenshtein";

function levSteps(a: string, b: string) {
    const absSteps = distance(a, b);
    // eslint-disable-next-line @typescript-eslint/no-misused-spread
    const relSteps = absSteps / Math.max([...a].length, [...b].length);
    return { absSteps, relSteps };
}

export interface FuzzyCallCacheKey {
    funcName: string;
    /**
     * The parts of function arguments that must match exactly for a cache hit.
     */
    exact: unknown;
    /**
     * The parts of function arguments that will be matched based on edit distance. Cache hits must have the same number
     * of fuzzy items. If multiple cache entries meet the match criteria, the one with the smallest number of character
     * edits per character will be used.
     */
    fuzzyItems: unknown[];
}

export interface FuzzyCallCacheValue {
    /** The original time taken by the async call. */
    delayMs: number;
    /** The original return value. */
    value: unknown;
}

export type FuzzyCallCacheEntry = [key: FuzzyCallCacheKey, value: FuzzyCallCacheValue];

export interface FuzzyCallCacheFunctionOptions<Args extends any[]> {
    /**
     * Given arguments to a cached function, returns a key.
     *
     * Levenshtein distance can be expensive to compute, so here are some tips for good fuzzy match performance:
     * - Try to make sure fuzzyItems grows as your app is used. Its length is checked first.
     * - Try to confine invariant data to `exact`, which is checked second.
     * - Try to make every item in fuzzyItems small. Ideally, each would contain only user input.
     *
     * The easiest way to remove the fuzzy items from `args` is to use `immer.produce`.
     */
    getKey: (...args: Args) => FuzzyCallCacheKey;
    /** Maximum number of character edits allowed in any `JSON.stringify(key.fuzzyItems[i])`. Default 0. */
    maxAbsoluteEditStepsPerItem?: number;
    /** Maximum number of character edits **per character** allowed in any `JSON.stringify(key.fuzzyItems[i])`. Default 0. */
    maxRelativeEditStepsPerItem?: number;
    /** Maximum number of character edits allowed in `JSON.stringify(fuzzyItems)`. Default Infinity. */
    maxAbsoluteEditSteps?: number;
    /** Maximum number of character edits **per character** allowed in `JSON.stringify(fuzzyItems)`. Default 1. */
    maxRelativeEditSteps?: number;
}

export interface FuzzyCallCacheOptions {
    delayMultiplier?: number;
}

export class FuzzyCallCache {
    private cache = new Map<string, FuzzyCallCacheValue>();
    private options: Required<FuzzyCallCacheOptions>;

    constructor(options?: FuzzyCallCacheOptions) {
        this.options = {
            delayMultiplier: options?.delayMultiplier ?? 0.1,
        };
    }

    /** Returns the cache entries. Use this to implement cache save. */
    getEntries(): FuzzyCallCacheEntry[] {
        return Array.from(this.cache.entries().map(([keyStr, value]) => [JSON.parse(keyStr), value]));
    }

    /** Sets the cache entries. Use this to implement cache load. */
    setEntries(newCacheEntries: FuzzyCallCacheEntry[]) {
        this.cache = new Map(newCacheEntries.map(([key, value]) => [JSON.stringify(key), value]));
    }

    /**
     * Caches an async function. If no `options` are given, `JSON.stringify(args)` must match exactly for a cache hit.
     */
    cachedAsyncFunction<Args extends any[], Ret>(
        func: (...args: Args) => Promise<Ret>,
        options?: FuzzyCallCacheFunctionOptions<Args>,
    ) {
        const opts: Required<FuzzyCallCacheFunctionOptions<Args>> = {
            getKey: options?.getKey ?? ((...args) => ({ funcName: func.name, exact: args, fuzzyItems: [] })),
            maxAbsoluteEditStepsPerItem: options?.maxAbsoluteEditStepsPerItem ?? 0,
            maxRelativeEditStepsPerItem: options?.maxRelativeEditStepsPerItem ?? 0,
            maxAbsoluteEditSteps: options?.maxAbsoluteEditSteps ?? Infinity,
            maxRelativeEditSteps: options?.maxRelativeEditSteps ?? 1,
        };

        return async (...args: Args): Promise<Ret> => {
            const key: FuzzyCallCacheKey = opts.getKey(...args);
            if (!key.funcName) {
                throw new Error(`Cached function must have a name; given ${func.name}`);
            }
            const keyStr = JSON.stringify(key);

            let exact = true;
            let least = this.cache.get(keyStr);
            let leastRelSteps = least ? 0.0 : 1.0;
            if (!least && key.fuzzyItems.length > 0) {
                exact = false;
                const startSearchMs = performance.now();
                console.log(`Exact cache miss for ${key.funcName}; searching for best match by edit distance...`);

                const keyExactStr = JSON.stringify(key.exact);
                const keyFuzzyStrs = key.fuzzyItems.map((fuz) => JSON.stringify(fuz));

                nextCacheEntry: for (const [cachedKeyStr, cachedValue] of this.cache) {
                    const cachedKey = JSON.parse(cachedKeyStr) as FuzzyCallCacheKey;
                    // Do some quick checks to start with because Levenshtein distance is kind of expensive to compute
                    if (cachedKey.funcName !== key.funcName) {
                        continue nextCacheEntry;
                    }
                    if (cachedKey.fuzzyItems.length !== key.fuzzyItems.length) {
                        continue nextCacheEntry;
                    }
                    if (JSON.stringify(cachedKey.exact) !== keyExactStr) {
                        // console.log("Exact argument mismatch");
                        // console.log(cachedKey.exact);
                        // console.log(key.exact);
                        continue nextCacheEntry;
                    }

                    if (opts.maxAbsoluteEditStepsPerItem < Infinity || opts.maxRelativeEditStepsPerItem < 1) {
                        for (let i = 0; i < key.fuzzyItems.length; i++) {
                            const { absSteps, relSteps } = levSteps(
                                JSON.stringify(cachedKey.fuzzyItems[i]),
                                keyFuzzyStrs[i],
                            );
                            if (
                                absSteps > opts.maxAbsoluteEditStepsPerItem ||
                                relSteps > opts.maxRelativeEditStepsPerItem
                            ) {
                                continue nextCacheEntry;
                            }
                        }
                    }

                    const { absSteps, relSteps } = levSteps(
                        JSON.stringify(cachedKey.fuzzyItems),
                        JSON.stringify(key.fuzzyItems),
                    );
                    if (absSteps > opts.maxAbsoluteEditSteps || relSteps > opts.maxRelativeEditSteps) {
                        continue nextCacheEntry;
                    }
                    if (relSteps < leastRelSteps) {
                        leastRelSteps = relSteps;
                        least = cachedValue;
                    }
                }

                console.log(
                    `Searched ${this.cache.size} cache entries in ${Math.round(performance.now() - startSearchMs)} ms`,
                );
            }

            if (least) {
                console.log(
                    `${exact ? "Exact" : "Fuzzy"} cache hit for ${key.funcName}; relative edit distance = ${leastRelSteps}`,
                );
                await new Promise<void>((resolve) => setTimeout(resolve, least.delayMs * this.options.delayMultiplier));
                return least.value as Ret;
            }

            console.log(`Cache miss for ${key.funcName}`);
            const startMs = performance.now();
            const value = await func(...args);
            const endMs = performance.now();
            this.cache.set(keyStr, { delayMs: endMs - startMs, value });
            return value;
        };
    }
}
