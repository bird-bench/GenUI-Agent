import connect from "connect";
import cors from "cors";
import { defaultTscApiRoute, TscServerOptions } from "../options";
import { dynamicGuestMiddleware } from "../middleware";
import { port } from "./shared";

async function runTscServer(options: Omit<TscServerOptions, "tscApiRoute">) {
    const app = connect();
    app.use(cors({ origin: "*" }));
    app.use(defaultTscApiRoute, dynamicGuestMiddleware(options));
    app.listen(port, () => {
        console.log(`Server listening on port ${port}`);
    });
}

void runTscServer({ typescriptModulePath: require.resolve("typescript"), currentDir: process.cwd() });
