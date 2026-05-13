import { Exports } from "./types";

/**
 * Provides packages to guest code. Keeps a mapping of package IDs to functions that return the package's exports, and a
 * similar mapping for subpackages.
 */
export class PackageProvider {
    private matchers = new Map<
        string,
        // eslint-disable-next-line @typescript-eslint/no-redundant-type-constituents
        { pattern: string | RegExp; getModule: (id: string, match: RegExpExecArray) => any | Promise<any> }
    >();

    /**
     * Adds the package with ID `id`. `getModule` should look like `() => import("<id>")`.
     */
    // eslint-disable-next-line @typescript-eslint/no-redundant-type-constituents
    addPackage(id: string, getModule: () => any | Promise<any>): void {
        this.matchers.set(id, { pattern: id, getModule });
    }

    /**
     * Adds every package whose ID matches `regExp`. The `getModule` function receives a package's whole module ID (e.g.
     * `"@mui/material/Button"`) and the object returned by `regExp.exec(id)`.
     *
     * Make sure `regExp` starts with `^`.
     */
    // eslint-disable-next-line @typescript-eslint/no-redundant-type-constituents
    addPackages(regExp: RegExp, getModule: (id: string, match: RegExpExecArray) => any | Promise<any>): void {
        this.matchers.set(regExp.toString(), { pattern: regExp, getModule });
    }

    /**
     * Imports a package or subpackage by ID.
     */
    async import(id: string): Promise<Exports | undefined> {
        if (id.startsWith(".")) {
            throw new Error(`Expected absolute module id; given ${JSON.stringify(id)}`);
        }

        for (const { pattern, getModule } of this.matchers.values()) {
            if (typeof pattern === "string") {
                if (id === pattern) {
                    return getModule(id, undefined as unknown as RegExpExecArray);
                }
            } else {
                const match = pattern.exec(id);
                if (match !== null) {
                    return getModule(id, match);
                }
            }
        }

        return undefined;
    }
}
