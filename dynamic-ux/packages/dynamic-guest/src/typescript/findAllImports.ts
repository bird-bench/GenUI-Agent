import ts from "typescript";
import { TranspileDiagnostic } from "../error/types";

export type FileLocation = Pick<TranspileDiagnostic, "line" | "column">;

/** Returns a mapping from each import id to the *last* location it was imported. */
export function findAllImports(filePath: string, text: string): Map<string, FileLocation> {
    const sourceFile = ts.createSourceFile(
        filePath,
        text,
        ts.ScriptTarget.Latest,
        false,
        filePath.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
    );

    const imports = new Map<string, FileLocation>();

    (function findNodeImports(node: ts.Node) {
        let specifier: ts.StringLiteral | undefined;
        if (ts.isImportDeclaration(node) && ts.isStringLiteral(node.moduleSpecifier)) {
            specifier = node.moduleSpecifier;
        } else if (
            ts.isCallExpression(node) &&
            ts.isToken(node.expression) &&
            node.expression.kind === ts.SyntaxKind.ImportKeyword &&
            node.arguments.length > 0 &&
            ts.isStringLiteral(node.arguments[0])
        ) {
            specifier = node.arguments[0];
        }
        if (specifier) {
            const { line, character } = sourceFile.getLineAndCharacterOfPosition(specifier.getStart(sourceFile));
            // TSC's line and character are 0-based, but we want 1-based
            imports.set(specifier.text, { line: line + 1, column: character + 1 });
        } else {
            ts.forEachChild(node, findNodeImports);
        }
    })(sourceFile);

    return imports;
}
