// @ts-check
import eslint from "@eslint/js";
import tseslint from "typescript-eslint";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
// @ts-expect-error eslint-plugin-import doesn't have type stubs
import importPlugin from "eslint-plugin-import";
import prettierConfig from "eslint-config-prettier";
import globals from "globals";
import { includeIgnoreFile } from "@eslint/compat";
import { fileURLToPath } from "node:url";

export default tseslint.config(
    eslint.configs.recommended,
    tseslint.configs.strictTypeChecked,
    tseslint.configs.stylisticTypeChecked,
    react.configs.flat.recommended,
    react.configs.flat["jsx-runtime"], // Apparently need this for React 17+
    reactHooks.configs["recommended-latest"],
    importPlugin.flatConfigs.recommended,
    prettierConfig,
    includeIgnoreFile(fileURLToPath(new URL(".gitignore", import.meta.url))),
    {
        ignores: ["packages/spark-ux/**"],
    },
    {
        files: ["**/*.{js,jsx,mjs,cjs,ts,tsx}"],
        plugins: {
            // Note: `plugins` tends to be populated by recommended configs
            "react-refresh": reactRefresh,
        },
        languageOptions: {
            ecmaVersion: "latest",
            sourceType: "module",
            parserOptions: {
                projectService: true,
                tsconfigRootDir: import.meta.dirname,
            },
            globals: {
                ...globals.browser,
                ...globals.node,
            },
        },
        settings: {
            react: {
                version: "detect",
            },
        },
        rules: {
            // ESLint core rules
            "array-callback-return": "off", // TypeScript checks this
            curly: "off", // Prettier fixes this
            eqeqeq: ["error", "smart"],
            "prefer-const": [
                "error",
                {
                    destructuring: "all",
                    ignoreReadBeforeAssign: true,
                },
            ],
            "no-useless-escape": "off", // Prettier fixes this
            "no-constant-binary-expression": "error",
            "no-constant-condition": "off", // The strict-boolean-expressions rule is an upgrade to this
            "no-empty": "off", // Annoying
            "no-fallthrough": "off", // TypeScript's noFallthroughCasesInSwitch is a better version of this
            "no-inner-declarations": "off", // Annoying
            "no-redeclare": "off", // TypeScript is better at detecting this for TypeScript
            "no-undef": "off", // TypeScript is better at detecting this
            "no-dupe-class-members": "off", // TypeScript is better at detecting this for TypeScript (it allows overloads)
            "no-empty-function": "off", // Annoying
            "prettier/prettier": "off", // Turn *off* ESLint formatting rules because we're using prettier
            "no-caller": "error",
            "no-implicit-coercion": "error",
            "no-new-wrappers": "error",
            "no-octal": "error",
            "no-octal-escape": "error",
            radix: "error",
            "no-var": "error",
            "no-useless-rename": "error",
            "no-useless-computed-key": "error",
            // Turn off spammy rules from @typescript-eslint
            "@typescript-eslint/no-explicit-any": "off",
            "@typescript-eslint/no-unsafe-assignment": "off",
            "@typescript-eslint/no-unsafe-member-access": "off",
            "@typescript-eslint/no-unsafe-call": "off",
            "@typescript-eslint/no-unsafe-argument": "off",
            "@typescript-eslint/no-empty-function": "off",
            "@typescript-eslint/no-inferrable-types": "off",
            "@typescript-eslint/no-unsafe-return": "off",
            "@typescript-eslint/no-this-alias": "off",
            "@typescript-eslint/require-await": "off",
            "@typescript-eslint/no-empty-object-type": "off",
            "@typescript-eslint/no-namespace": "off", // Sorry, we use these
            "@typescript-eslint/no-confusing-void-expression": "off", // They don't confuse me
            "@typescript-eslint/consistent-type-definitions": "off", // I prefer `interface` but `type` is sometimes better
            "@typescript-eslint/consistent-indexed-object-style": "off", // I like index signatures
            "@typescript-eslint/prefer-optional-chain": "off", // Too fussy; its fixes induce lint errors about ?? vs ||
            "@typescript-eslint/no-unnecessary-condition": "off", // Too fussy; gets in the way of exhaustive case matching
            // Add some additional strictness rules, and tone down some recommended rules
            "@typescript-eslint/no-unsafe-function-type": "error",
            "@typescript-eslint/no-wrapper-object-types": "error",
            "@typescript-eslint/strict-boolean-expressions": [
                "error",
                {
                    allowAny: true,
                    allowNullableObject: true,
                    allowNullableBoolean: true,
                    allowNullableNumber: true,
                },
            ],
            "no-return-await": "off",
            "@typescript-eslint/return-await": "error",
            "no-unused-vars": "off",
            "@typescript-eslint/no-unused-vars": [
                "warn",
                {
                    vars: "all",
                    args: "all",
                    caughtErrors: "all",
                    varsIgnorePattern: "^_",
                    argsIgnorePattern: "^_",
                    caughtErrorsIgnorePattern: "^_",
                    destructuredArrayIgnorePattern: "^_",
                },
            ],
            "@typescript-eslint/restrict-plus-operands": [
                "error",
                {
                    skipCompoundAssignments: false,
                    allowAny: true,
                },
            ],
            "@typescript-eslint/restrict-template-expressions": [
                "error",
                {
                    allowNumber: true,
                    allowBoolean: true,
                    allowAny: true,
                    allowNullish: true,
                },
            ],
            // Import rules
            "import/named": "off", // TypeScript does this
            "import/namespace": "off", // TypeScript does this
            "import/default": "off", // TypeScript does this
            "import/no-named-as-default": "off", // WAY too slow (just this rule took over a minute for this repo)
            "import/no-named-as-default-member": "off", // TypeScript does this
            "import/no-unresolved": "off", // TypeScript does this
            "import/no-cycle": "off", // Not in VS Code because it's so slow, but definitely in CI
            "import/no-self-import": "error",
            // React rules
            "react/prop-types": "off", // TypeScript does this
            "react-hooks/rules-of-hooks": "error",
            "react-hooks/exhaustive-deps": [
                "error",
                {
                    additionalHooks: "(useAsyncEffect|useQueryLite)",
                },
            ],
            "react/jsx-key": ["error", { checkFragmentShorthand: true }],
            // Warn about non-components being exported from .tsx files (defeats react-refresh)
            "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
        },
    },
);
