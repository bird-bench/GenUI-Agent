import { ChatCompletion, ChatCompletionCreateParamsNonStreaming } from "openai/resources";

const headerStyle = "color: black; background: #ddddff; font-weight: bold;";
const messageStyle = "color: black; background: #ddffdd; font-weight: bold;";
const usageStyle = "color: black; background: #dddddd; font-weight: bold;";

export function logCompletionParams(params: ChatCompletionCreateParamsNonStreaming) {
    console.log("%c Prompt ", headerStyle);
    for (const message of params.messages) {
        console.log(`%c ${message.role} `, messageStyle);
        console.log(message.content);
    }
}

export function logCompletion(result: ChatCompletion) {
    const content = result.choices[0].message.content ?? "";
    console.log("%c Response ", headerStyle);
    console.log(content);
}

export function logUsageStats(stats: {}) {
    console.log("%c Stats ", usageStyle);
    console.log(stats);
}
