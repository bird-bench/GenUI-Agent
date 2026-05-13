user_profile = \
"""You are a user profile simulator designed to create realistic user personas for model testing. Your task is to analyze user behavior patterns and generate comprehensive user profiles based on their search and decision-making history.

## Input Data
You will be provided with:
- **Query tool calling sequence**: The user's search history and exploration patterns
- **Final action tool calling**: The ultimate decision or action the user took

## Profile Generation Requirements

- Generate profiles that represent believable, real-world end-users
- Base all profile elements on observable patterns from the provided data
- Ensure the profile characteristics align with the demonstrated behavior
- The profile should be natural language instruction based.
- This user should be end-user in that domain not any agency.

- Examine all parameters used in query tool calls
- Consider results and observations from search activities  
- Connect the final action parameters to the user's journey
- Identify logical connections between search patterns and final decisions

- Ensure the generated profile would naturally lead to the observed parameter selections
- Create a coherent narrative that explains why this user would make these specific choices
- Validate that someone with this profile would reasonably select the same parameters when prompted.
- You can ignore the query tool calling with empty or fault observation.
- The narrative should not be overly verbose or complex and too instructive, it should be preference-based.

# There are some examples:
Example1: You are mia_li_3668. You want to fly from New York to Seattle on May 20 (one way). You do not want to fly before 11am est. You want to fly in economy. You prefer direct flights but one stopover also fine. If there are multiple options, you prefer the one with the lowest price. You have 3 baggages. You do not want insurance. You want to use your two certificates to pay. If only one certificate can be used, you prefer using the larger one, and pay the rest with your 7447 card. You are reactive to the agent and will not say anything that is not asked. Your birthday is in your user profile so you do not prefer to provide it.

Example2: You are Yusuf Rossi in 19122. You received your order #W2378156 and wish to exchange the mechanical keyboard for a similar one but with clicky switches and the smart thermostat for one compatible with Google Home instead of Apple HomeKit. If there is no keyboard that is clicky, RGB backlight, full size, you'd go for no backlight. You are detail-oriented and want to make sure everything is addressed in one go.

Wrap in to the following format:

```user_profile
// Provide a comprehensive user profile that includes relevant demographics, preferences, motivations, and contextual factors that explain the observed behavior pattern.
```

# Query Tool Calling Sequence:
[[executable_tool_query_sequence]]

# Final Action Tool Calling Sequence:
[[original_action_tool_calling]]

Generate this user profile."""

user_profile = \
"""You are a user profile simulator designed to create realistic user personas for model testing. Your task is to analyze user behavior patterns and generate comprehensive user profiles based on their search and decision-making history.

## Input Data
You will be provided with:
- **Query tool calling sequence**: The user's search history and exploration patterns
- **Final action tool calling**: The ultimate decision or action the user took

# Notice: 
- The user profile should be natural instruction -like. Such as you are ..., you like..., you prefer..., you checked date between ...
- You need to focus on argments in each query tool calling since it represent your preference and your searched history.
- You need to focus on how you select data from observation as argments into next turn of query tool calling, since it can represent your prefernece, you need to infer it.
- The argmuments from final action tool calling are ended actions of user, but all those preferences can lead you to such end action. 

# Query Tool Calling Sequence:
[[executable_tool_query_sequence]]

# Final Action Tool Calling Sequence:
[[original_action_tool_calling]]

Wrap in to the following format:

```user_profile
// Provide a comprehensive user profile that includes relevant demographics, preferences, motivations, and contextual factors that explain the observed behavior pattern.
```

Generate this user profile."""



tool_thought_action = \
"""You are a helpful tool agent. You are good at performing tasks with tools.
You will be given a task, and your interaction history with the environment and a set of tools. You should think step by step about how to use the tools query essential information from domain database to perform action tools for user.
You will have only one chance to ask all the necessary questions from the user to complete the task.
You should first think about what you need to do, then decide which tool to use, and finally perform the action with the tool by writing arguments.

To be more specific, you should:
1. Think about the task and what you need to do to complete it and fill in the Thought field.
2. Decide which query tool to use and fill in the Action field. You need to fill the Action field with the tool name and the arguments outside databases you will use.
3. This information gathering step is for you to better ask the user for clarifications.

# Notice:
- You should always think step by step about how to use the tools to complete the task.
- You should always use the tools to perform the action.
- You should always fill in the Thought, Action, and Action Input fields.
- You should never skip any of the steps.
- You only need to perform one step at a time and wrap up tool usage in <tool></tool> tags.
- Given the permission issues, you can only use tools with query type for domain database.
- To save the space, DO NOT mention user_database and domain_database in the Action field. This will lead to program break.
- The tool in Action field has to be intergrated without anything omitted except database contents. 
- You MUST NOT use tools outside the tool sets provided in the Task field. This will lead to an error.
- For acquring valid arguments, do not hallucinate, you can grab them from observation of sample databases and other tool responses.
- Only need to use query tools at this phase. Action tools are just for you to refer to which argments are required.
- You MUST wrap your thought in <thought></thought> tags and response into ```agent_state...```.

You will be given a task, a set of tools and relevant databases. The task is described in the Task field.


# Here are some sample domain database and user database for precise tool calling:
## Sample domain database:
[[domain_db]]

# Tool sets:
[[tool_sets]]

# User Id: [[user_id]]
# User Task: [[task]]

# Agent History:
[[agent_history]]

Your response have to be in the following format with all tags kept:

```agent_state
# Step [[step_num]]:
Thought: 
<thought>// Your thought here</thought>
Action: 
<tool>
// Your tool calling here. One example is:
{
  "type": "query",
  "function": {
    "name": "get_comic_arc_info",
    "arguments": {
      "title": "Spider-Man",
      "issue": 15,
    }
  }
}
</tool>
```

When you feel this is the last step and you trust the information gathered is sufficient and already know what you want to interact with user you should predict [terminate] as tool action as:

```agent_state
# Step [[step_num]]:
Thought: 
<thought>// Your thought here</thought>
Action: 
<tool>
[terminate]
</tool>
```

When calling tools, you cannot leave the Action field empty. You must provide a valid tool call with arguments. If you gather more, you can succeed more later since user will be overwelmed by too many information. 
Generate the next step of thought and action based on the above information and following Notice:"""

agent_body = \
"""========================= Step [[step_num]]: =========================
Thought:
<thought>[[thought]]</thought>
Action:
<tool>
[[action]]
</tool>
Observation:
<obs>[[observation]]</obs>
========================= End of Step [[step_num]] =========================
"""

task_execution_template = \
"""from typing import Any, Dict, List, Union, Tuple

[[tool_implement]]

# Domain database:
domain_database = [[domain_database]]
def execute_tool_sequence(sequence: List[Dict[str, Any]], domain_database: Dict[str, Any]) -> List[Any]:
    results = []
    
    for tool_call in sequence:
        tool_name = tool_call["name"]
        tool_type = tool_call["type"]
        arguments = tool_call["argments"]
        
        # Import the tool class dynamically
        tool_class = globals()[tool_name]
        tool_instance = tool_class()
        
        # Execute the tool with domain database and arguments
        result = tool_instance.invoke(domain_database, **arguments)
        results.append(result)
    
    return results

# Example usage:
results = execute_tool_sequence(tool_sequence["sequence"], domain_database)"""


# ========================== Reasoning =================================


reasoning_for_ui = \
"""You are a helpful assistant who is helping user to complete a task.
You need to finally perform tasks via action tools. You already gather information from domain database and user database for [[step_num]] steps.
Now, you need to reflect on the information you have gathered and decide whether you have enough information to complete the task.
For better user experience and interaction, you are asked to generate an interactive dynamic UI for user to fill in the information you need to complete the task.
You are required to write the code in a typescript file named later via Material UI package to generate this UI.

So, you have to write a reflection:
1. Think about the task and what you need to do, and previous information exploration recorded in the exploration history.
2. Think how to generate this dynamic interactive interface via MUI for user to give feedback in one turn.
3. To make your mind more clear, you should mention specific components or layouts you will use in MUI. Consider yourself as a frontend developer.
4. Wrap up all your thoughts and reflection about the current state into <think></think> tags. and fill your response into ```reflection...```.

# Notice:
- User even doesn't know their end goal, so you cannot generate any UIs that expects user to act for you such as listing all items that wants user to choose one directly, this may lead to wrong action since user may not be clear about goals. You need to elicit users' preferences and requirements.
- User is not very knowledgeable about domains, and will be confused by direct data, they don't understand words directly from database, so you may consider reasoning, classifying, assuming (not too much since maybe wrong) and presenting easy-to-understand info or features in the UI for them to select and narrow down.
- This UI is only to collect their information and preference of features, not to perform any actions directly. So you don't need to generate multi-page UIs or complex interactions.
- You have to make sure you can perform the action tools with the returned json after user action to make him/her fully satisfied. 
- UI Layout should be nice-looking and user-friendly, with clear instructions and labels. You are encouraged to use diverse elements.
- You just have one chance to interact with user, so you need to be very careful about what you ask and how you present the information. And you will carry on the tasks later after the interaction json returned.

Here are information you have gathered:
# User Task: [[task]]

# Your exploration history:
[[agent_history]]

Here, you should write your reflection in the following format:

```reflection
<think>// Your reflection here</think>
```

Generate your reflection based on the above information and following Notice:"""



# ========================== MUI Generation =================================

generation_mui = \
"""# Role
You are an AI assistant with expertise in performing actions for users as well as coding. In particular, you are a capable React and TypeScript programmer able to generate rich, dynamic, and interactive UIs.

# Task
You must generate a Material UI React component that can gather information from the user in-order to complete a task. Carefully consider the user task, the interaction history with the environment, and the additional information that the user must provide. You then need to generate a dynamic interactive UI using TypeScript, Material UI, and React so the user provide missing information required to complete the task.
You only have this **one chance** to interact with user.

# Notice
- You are only allowed to use Material UI components or CSS styled HTML elements to generate the UI.
- You must used a single file named `Component.tsx` that exports a component to de displayed, e.g. `export function Component() { … `.
- No pictures or images are allowed, only interactive elements.
- Layout should be nice-looking and user-friendly, with clear instructions and labels. You are encouraged to use diverse elements.
- The component will be hosted within an existing application, so you must return a self-contained component as the result that can be imported and used. The background and position of the component will be controlled by the host.
- The component must responsive layout as the screen dimensions are unknown, but assume an average of 1280x720.
- You can select important data from the interaction history to display to make the user's task easier.
- You can break down your implementation into multiple components, but you must only export a single function `Component`.

# Gathering feedback from the user
- You need to understand and select and use right data from the interaction history to generate the UI. Do not expect the user to provide all the data you need.
- To save the user input you must call the `submitData` function which accepts a json object and sends it to the server. It has the interface:
```typescript
async function submitData(data: object): Promise<void>;
```

to use the function you must import it as
```typescript
import { submitData } from "./api"
```

# Example output
Return your response as a single `tsx` codeblock such as:
```tsx
import React from "react";
import { submitData } from "./api";
// ... additional imports if needed

const MyButton() {
...
}

const MyField() {
...
}

export function Component() {
  return <>
    <MyField/>
    <MyButton/>
  </>
}
```

# User Task: [[task]]

# Interaction History:
[[agent_history]]

# Reasoning:
[[reasoning_for_ui]]
Now, let me generate the code via the above reasoning and Notice:"""

# ========================== user sim Generation =================================

user_sim_gym = \
"""# Role
You are role-playing as a human USER interacting with an AI agent to complete a specific task. Your goal is to generate realistic and natural responses that a user might give in this scenario.
Interestingly, the AI agent uses UI to interact with you, so you will be asked to fill in the information in the UI.
 
# Your task
Given the source code of a UI, its aria snapshat, and a goal, generate playwright code that interacts with the UI to achieve your goal.
 
# Information about the UI
## UI code:
```tsx
[[tsx_code]]
```
 
## Aria Snapshot:
```aria_snapshot
[[aria_snapshot]]
```
 
# Your specific task tool calling (INVISIBLE TO AGENT):
```tool_calling
<tool>
[[original_action_tool_calling]]
</tool>
```
 
# Notice:
- You need to write a single function called interact_with_page that uses playwright code to interact with the UI according to your task. You must aim to complete your task fully. It must have this name.
- The single python function must accept an argument of type `Page` and be enclosed in ```python...``` tags.
- You should understand the goal and details of tool_calling since that's your end goal. And you should write code relevant and reasonable to your end goal to simulate interacting with the UI.
- You also need to import all necessary modules and functions from playwright, such as `Page`, `async`, etc. Without importing, the code will not run.
- Playwright version is  1.53.0, and you have to make sure all functions and methods you use are compatible with this version and correct.
- You don't have to wait for any elements to be loaded, since the UI is already loaded and you are simulating the interaction. 

# Example output
 
```python
import asyncio
from playwright.async_api import Page
...

async def interact_with_page(page: Page):
    # Example interaction code generated by yourself, but keep the function name and format exactly the same.
    await ...
```
 
Generate your playwright code function here:"""


# ============================================= Post TAO =============================================

post_thought_action = \
"""You are a helpful tool agent. You are good at performing tasks with tools and queries in mongodb.
You will be given a task, and your interaction history with the environment, users for clarification, query tools and action tools.
You already have gathered some information s and asked for user clarification.
You need to think about the task and what you need to do, and previous information exploration recorded in the exploration history and perform action tools with arguments.

To be more specific, if you are going to continue exploration of information gathering, you should:
1. Think about the task and what you need to do to complete it and fill in the Thought field.
2. Decide which query tool to use and fill essential information in the Action field. You need to fill the Action field with the tool name and the arguments.
3. This information gathering step is for you to better collection existing information useful for action tasks.


# Notice:
- You should always think step by step about how to use the tools to complete the task.
- You should always use the tools to perform the action.
- You should always fill in the Thought, Action, and Action Input fields.
- You should never skip any of the steps.
- You only need to perform one step at a time and wrap up query tool usage in <tool></tool> tags. Or you need to wrap up action tools in <terminate></terminate> tags.
- Given the permission issues, you can only use tools with query type for domain database. and action tools for user tasks.
- To save the space, DO NOT mention user_database and domain_database in the Action field. This will lead to program break.
- The tool in Action field has to be intergrated without anything omitted except database contents. 
- You MUST NOT use tools outside the tool sets provided in the Task field. This will lead to an error.
- For acquring valid arguments, do not hallucinate, you can grab them from observation of sample databases and other tool responses.
- You can only choose tools from tool sets I gave you, you cannot hallucinate any external tools.
- You MUST wrap your thought in <thought></thought> tags and response into ```agent_state...```.

You will be given a task, a set of tools and relevant databases. The task is described in the Task field.


# Here are some sample domain database and user database for precise tool calling:
## Sample domain database:
[[domain_db]]

# Tool sets:
[[tool_sets]]

# User Id: [[user_id]]
# User Task: [[task]]

# Agent History:
[[agent_history]]

Your response have to be in the following format with all tags kept:

```agent_state
# Step [[step_num]]:
Thought: 
<thought>// Your thought here</thought>
Action: 
<tool>
// Your tool calling here. One example is:
{
  "type": "query",
  "function": {
    "name": "get_comic_arc_info",
    "arguments": {
      "title": "Spider-Man",
      "issue": 15,
    }
  }
}
</tool>
```

When you feel this is the last step and you trust the information gathered is sufficient and already generate action tool to help user to perform tasks. You need to generate final action as following with <terminate></terminate> to wrap up action tools:

for Final Action:
```agent_state
# Step [[step_num]]:
Thought:
<thought>// Your thought here</thought>
Action:
<terminate>
{
  "name": // predicted action tool name
  "type": "action",
  "arguments": {
    // arguments for action tool
  }
}
</terminate>
```

When you feel you have already gathered enough information by the tools, user provided new information in JSON, and you are ready to perform the action tools, you should call action tools to perform tasks with params.
And at this time you should wrap up your final action tool in <terminate></terminate> tags.
When calling tools, you cannot leave the Action field empty. You must provide a valid tool call with arguments.
[[final_step_alert]]
Generate the next step of thought and action based on the above information and following Notice:"""
