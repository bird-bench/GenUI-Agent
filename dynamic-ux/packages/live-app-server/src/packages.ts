import { addMuiIconsMaterialPackage, addMuiMaterialPackage, PackageProvider } from "@msr-cambridge-uk/dynamic-guest";

export const packageProvider = new PackageProvider();

packageProvider.addPackage("@emotion/css", () => import("@emotion/css"));
addMuiIconsMaterialPackage(packageProvider);
addMuiMaterialPackage(packageProvider);
packageProvider.addPackage("immer", () => import("immer"));
packageProvider.addPackage("react", () => import("react"));
packageProvider.addPackage("react-dom", () => import("react-dom"));
packageProvider.addPackage("use-immer", () => import("use-immer"));
packageProvider.addPackage("zustand", () => import("zustand"));
packageProvider.addPackage("@msr-cambridge-uk/spark-ux", () => import("@msr-cambridge-uk/spark-ux"));
packageProvider.addPackage("recharts", () => import("recharts"));

export const packageDependencies = {
    "@emotion/css": (await import("@emotion/css/package.json")).version,
    "@mui/icons-material": (await import("@mui/icons-material/package.json")).version,
    "@mui/material": (await import("@mui/material/package.json")).version,
    immer: (await import("immer/package.json")).version,
    react: (await import("react/package.json")).version,
    "react-dom": (await import("react-dom/package.json")).version,
    "use-immer": (await import("../package.json")).dependencies["use-immer"],
    zustand: (await import("zustand/package.json")).version,
};
