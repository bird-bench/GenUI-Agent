export const defaultTscApiRoute = "/tsc";
export const defaultJsonSizeLimit = "5mb";

export interface TscServerOptions {
    currentDir: string;
    typescriptModulePath?: string;
    tscApiRoute?: string;
    jsonSizeLimit?: string;
}
