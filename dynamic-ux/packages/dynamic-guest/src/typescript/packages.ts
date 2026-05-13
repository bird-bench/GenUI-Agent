import { PackageProvider } from "./packageProvider";

const muiPackages: { [id: string]: () => Promise<any> } = {
    "@mui/material": () => import("@mui/material"),
    "@mui/material/locale": () => import("@mui/material/locale"),
    "@mui/material/styles": () => import("@mui/material/styles"),
    "@mui/material/transitions": () => import("@mui/material/transitions"),
};

export function addMuiMaterialPackage(packageProvider: PackageProvider) {
    for (const [id, getModule] of Object.entries(muiPackages)) {
        packageProvider.addPackage(id, getModule);
    }
    packageProvider.addPackages(/^@mui\/material\/(.*)/, async (_id, match) => {
        const muiMaterial = await import("@mui/material");
        // This subpackage import assumes that every component is exported from index.js with the same name as the
        // module it's defined in (which seems to be true)
        return (muiMaterial as any)[match[1]];
    });
}

export function addMuiIconsMaterialPackage(packageProvider: PackageProvider) {
    packageProvider.addPackage("@mui/icons-material", () => import("@mui/icons-material"));
    packageProvider.addPackages(/^@mui\/icons-material\/(.*)/, async (_id, match) => {
        const muiIconsMaterial = await import("@mui/icons-material");
        // This subpackage import assumes that every component is exported from index.js with the same name as the
        // module it's defined in (which seems to be true)
        return (muiIconsMaterial as any)[match[1]];
    });
}
