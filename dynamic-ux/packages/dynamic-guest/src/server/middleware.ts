import http from "http";
import { EventEmitter } from "events";
import connect from "connect";
import bodyParser from "body-parser";
import { defaultJsonSizeLimit, TscServerOptions } from "./options";
import { TscRequest } from "../typescript/tsc";
import { tscWorker } from "./workerPool";

export function dynamicGuestMiddleware(options: Omit<TscServerOptions, "tscApiRoute">): connect.NextHandleFunction {
    const jsonMiddleware = bodyParser.json({ limit: options.jsonSizeLimit ?? defaultJsonSizeLimit });

    return function dynamicGuestMiddleware(
        req: connect.IncomingMessage,
        res: http.ServerResponse,
        next: connect.NextFunction,
    ) {
        jsonMiddleware(req, res, (err) => {
            if (err) {
                return next(err);
            }
            if (req.method !== "POST") {
                return next();
            }

            let signal: EventEmitter | undefined = new EventEmitter();
            res.on("close", () => {
                signal?.emit("abort");
                signal = undefined;
            });

            if (signal === undefined) {
                console.warn("Transpile aborted by client before starting");
                return;
            }

            tscWorker(signal, (req as unknown as { body: TscRequest }).body, options).then(
                (result) => {
                    signal = undefined;
                    console.log("Transpile stats:", JSON.stringify(result.stats));
                    res.setHeader("Content-Type", "application/json");
                    res.end(JSON.stringify(result));
                },
                (error: unknown) => {
                    if (!signal) {
                        console.warn("Transpile aborted by client");
                        return;
                    }
                    signal = undefined;
                    console.error("Error in transpile:", error);
                    res.statusCode = 500;
                    res.end(JSON.stringify({ error: "Internal server error" }));
                },
            );
        });
    };
}

export * from "./options";
