import type { Plugin } from "vite";
import { defaultTscApiRoute, TscServerOptions } from "./options";
import { dynamicGuestMiddleware } from "./middleware";

export function dynamicGuest(options: TscServerOptions): Plugin {
    return {
        name: "vite-plugin-dynamic-guest",
        configureServer(server) {
            const route = options?.tscApiRoute ?? defaultTscApiRoute;
            server.config.logger.info(`Adding route ${route}`);
            server.middlewares.use(route, dynamicGuestMiddleware(options));
        },
    };
}

export * from "./options";
