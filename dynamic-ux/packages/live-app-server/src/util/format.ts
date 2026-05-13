export function extractFirstBlock(content: string): string | undefined {
    const lines = content.trim().split("\n");
    let textLines: string[] | undefined = undefined;
    for (const line of lines) {
        if (line.startsWith("```")) {
            if (!textLines) {
                textLines = [];
            } else {
                break;
            }
        } else {
            if (textLines) {
                textLines.push(line);
            }
        }
    }
    // Note: allowing unclosed code blocks
    return textLines?.join("\n");
}
