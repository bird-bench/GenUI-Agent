export interface OpenFileDialogOptions {
    mediaTypes?: string;
    multiple?: boolean;
}

export function openFileDialog(options?: OpenFileDialogOptions) {
    const mediaTypes = options?.mediaTypes;
    const multiple = options?.multiple ?? false;
    return new Promise<FileList | null>((resolve) => {
        const input = document.createElement("input");
        input.type = "file";
        input.style = "display: none; position: absolute; visibility: hidden;";
        if (mediaTypes !== undefined) {
            input.accept = mediaTypes;
        }
        input.multiple = multiple;
        input.onchange = (event: Event) => {
            resolve((event.target as HTMLInputElement).files);
            document.body.removeChild(input);
        };
        document.body.appendChild(input);
        input.click();
    });
}
