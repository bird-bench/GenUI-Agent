import type { EventEmitter } from "events";
import Piscina from "piscina";
import type { tscWorker as origTscWorker } from "./worker";

const pool = new Piscina({
    filename: require.resolve("./worker"),
    idleTimeout: 5 * 60 * 1000, // Shut down idle worker threads after 5 minutes
});

export function tscWorker(
    signal: EventEmitter,
    ...args: Parameters<typeof origTscWorker>[0]
): ReturnType<typeof origTscWorker> {
    return pool.run(args, { name: "tscWorker", signal });
}
