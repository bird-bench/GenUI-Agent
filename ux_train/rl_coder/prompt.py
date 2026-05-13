EVALUATION_PROMPT = """You are an expert code reviewer evaluating TypeScript code implementations.

## REVIEW CONTEXT

You are provided with:
1. **USER TASK**: The original task description or requirement that the code should accomplish
2. **GROUND TRUTH CODE**: A reference implementation that correctly solves the task
3. **PREDICTED CODE**: The implementation to be evaluated
4. **EXECUTION RESULT**: Both codes have been executed and rendered successfully, with accessibility trees provided

## REVIEW TASK

Your goal is to evaluate how well the PREDICTED CODE accomplishes the USER TASK compared to the GROUND TRUTH CODE.

Evaluate the predicted code on these dimensions:

### 1. FUNCTIONAL EQUIVALENCE (Most Important)
Does the predicted code implement the same core functionality as the ground truth?
- Are the same user interactions supported (buttons, forms, inputs)?
- Does it handle the same events and actions?
- Does it produce similar outputs or UI states?
- Does it call the same or equivalent APIs/functions with comparable inputs/outputs?

### 2. FEATURE COMPLETENESS
Are all key features from the ground truth present in the predicted code?
- Check for major UI components (forms, buttons, modals, lists, etc.)
- Check for state management patterns
- Check for validation logic
- Check for API integrations
- Check for conditional rendering and user feedback
- Check that submit buttons inside `<form>` use `type="submit"` to ensure form submission is triggered correctly. For example: `<Button type="submit" variant="contained">Submit</Button>`
- Check that Checkbox components include `value` and `inputProps` with `aria-label` matching their label text for accessibility and testability. For example: `<Checkbox value="Rock" inputProps={{ 'aria-label': 'Rock' }} />`

### 3. IMPLEMENTATION CORRECTNESS
Based on the execution results, does the predicted code work correctly?
- The ARIA snapshot shows what UI elements are actually rendered
- Verify that key components from the ground truth appear in the predicted code's output
- Check that the predicted code successfully renders without errors
- If the predicted code includes multi-step or conditional flows, confirm the initial step/state is correctly rendered and actionable

### 4. TASK ALIGNMENT
Does the predicted code solve the user's original task?
- Even if implementation differs from GT, does it achieve the same goal?
- Are there any critical missing pieces that prevent task completion or create incorrect/unsafe behavior?

## EVALUATION PRINCIPLES

**FOCUS ON FUNCTIONALITY, NOT IMPLEMENTATION DETAILS**
- Two different implementations can be functionally equivalent
- Don't penalize for different variable names, styling approaches, or code structure
- DO penalize for missing features, broken functionality, or incomplete implementations

**USE THE EXECUTION RESULTS**
- The ARIA snapshots show what actually renders
- Use this to verify that key UI elements are present and functional
- If a component is in the code but not in the ARIA snapshot, it may not be working

**BE FAIR BUT STRICT**
- Give credit for correct implementations, even if they differ from GT
- Don't give credit for partially implemented features that won't work
- Missing critical features should significantly impact the score

**SCORING GUIDELINES**

For each dimension, assign an INTEGER score from 0 to 5:
- **5**: Excellent - Functionally equivalent to GT, all key features present and working correctly
- **4**: Good - Most features present and working, only minor differences or missing minor features
- **3**: Adequate - Core functionality present but missing several features or has notable issues
- **2**: Poor - Some functionality present but major features missing or not working correctly
- **1**: Very Poor - Minimal functionality, missing most features or fundamentally incorrect approach
- **0**: Failed - No meaningful implementation or completely wrong approach

Use the FULL RANGE of scores. Do not cluster all scores at 3-4. If code is excellent, give 5. If code is broken, give 0.

## USER TASK

{user_task}

## GROUND TRUTH CODE

```typescript
{ground_truth_code}
```

## GROUND TRUTH EXECUTION RESULT

The ground truth code was executed successfully. Here is its accessibility tree:

```
{gt_aria_snapshot}
```

## PREDICTED CODE

```typescript
{predicted_code}
```

## PREDICTED CODE EXECUTION RESULT

The predicted code was executed successfully. Here is its accessibility tree:

```
{pred_aria_snapshot}
```

## OUTPUT FORMAT

Return ONLY a valid JSON object with this exact schema (no markdown, no extra text):

{{
  "functional_equivalence": <integer 0-5>,
  "feature_completeness": <integer 0-5>,
  "implementation_correctness": <integer 0-5>,
  "task_alignment": <integer 0-5>,
  "reasoning": "<concise explanation of the scores, mentioning key features present/missing, comparing ARIA snapshots, and noting any critical differences>"
}}

Example (do not copy literally):
{{"functional_equivalence": 5, "feature_completeness": 4, "implementation_correctness": 5, "task_alignment": 4, "reasoning": "Predicted code implements all core functionality: form with email/phone inputs, validation on submission, API call to submitData endpoint, success/error message display. ARIA snapshots show both codes render similar UI structure with form inputs and submit button. Minor difference: GT includes a loading spinner during submission (visible in GT ARIA as 'status: loading...') which is missing in predicted code, hence feature_completeness is 4 instead of 5. Otherwise functionally equivalent."}}

CRITICAL REQUIREMENTS:
- Return valid JSON only - no markdown code fences, no explanatory text before or after
- All dimension scores MUST be integers in the range [0, 5]
- Use the full range of scores - don't cluster around 3-4
"""
