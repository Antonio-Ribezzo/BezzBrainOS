# BezzBrainOS 1.0.0 • Skills and planner

This release covers the four functional milestones after v0.19.5. Back up the data store before upgrading. Keep the existing installation and avoid running --init on it. Use a matching extension and Python core.

## Study and research

Import a trusted text document in Knowledge or with /document-import. A new document starts restricted. Try these commands in the terminal with vocabulary from the text.

```text
/drill --document ID accounting
/sources --category "Cost accounting" inventory
/economics 1000 25 15 120
```

- **Drill** masks one word per sentence and includes an answer key with source locations. It uses up to six matching sentences from the top three passages. It works best with full sentences containing the topic.
- **Sources** shows the best matching passage from each of up to three distinct local documents. It can include restricted material. Research covers the imported library. No web fetch is performed.
- **Economics** takes fixed costs, unit selling price, variable unit cost and optional whole units, all in the same currency and period. Enter nonnegative values with at most two decimal places. The example yields a contribution of 10 per unit, break-even at 100 units and a result of 200 at 120 units. The calculation assumes constant price and variable cost per unit.

In VS Code, choose **Knowledge → Skills** for the selected category or **Skills** on a document. Choose **Economics** from Assistant or **BezzBrainOS: Calculate break-even** from the Command Palette.

## Reviewed skills

For eligible material, explicitly set document visibility to personal or public, then authorize cloud for a nonprivate session. The research comparison needs two different eligible documents. Select a category or all documents for it. Scope can be omitted or set with --document ID or --category NAME before the topic. Use double quotes around a category with spaces.

```text
/skill quiz --document ID fixed costs
/skill cards --category accounting inventory
/skill lesson amortization
/skill brief market demand
/skill compare --category interviews onboarding
/skill venture customer retention
/skill interview purchase decisions
```

| Mode | Requested result |
|---|---|
| quiz | Practice questions followed by an answer key |
| cards | Front and back of flashcards |
| lesson | Guided explanation, example and self-check |
| brief | Findings, limitations and open questions |
| compare | Source-by-source comparison and disagreements |
| venture | Business assumptions and a measurable experiment |
| interview | Customer discovery questions and disconfirming signals |

Read the preview and approve only material you may share. Cancel to stop before inference. The same flow is available under Knowledge → Skills. The core searches using the topic alone, adds the selected instructions and rechecks the exact evidence and authorization before a single Luna attempt. The approved request and answer are saved locally with source references and excluded from subsequent automatic cloud context. A warning flags missing or unknown [K1]-style labels. It cannot verify factual accuracy or enforce the requested answer format. Check claims against the source text.

## Planner

Choose **Planner** in Assistant or **BezzBrainOS: Open local planner**. Pick a view, create an item, choose a template, or select **Update a goal or task** to manage by title. The command field takes the text after /planner. In the terminal, enter the full command.

```text
/planner help
/planner plan study today Accounting exam
/planner agenda 14
/planner goals
/planner tasks GOAL_ID
/planner task GOAL_ID today Review inventory
/planner repeat TASK_ID 7
/planner done TASK_ID
```

Replace IDs with those displayed on creation. Dates accept YYYY-MM-DD or today in local time. A dash means no due date or no parent. The planner is shared by all sessions of this installation. It contains at most 1,000 goals and tasks combined, each with a title up to 160 characters.

| After /planner | Behavior |
|---|---|
| agenda [DAYS] | Overdue and upcoming open items through today plus 0–365 days, default 7 |
| today | Overdue items and items due today |
| goals | Goals and progress from linked tasks |
| tasks [GOAL_ID or all] | Open tasks by default. A goal ID includes its completed tasks. Use all for every task |
| goal DATE TITLE | Create a goal |
| task GOAL_ID DATE TITLE | Create a task under an open goal. Use - for a standalone task |
| plan study / research / launch | Choose one template followed by start date and goal title. Review the goal and four dated tasks together |
| move ID DATE | Reschedule or clear a date |
| rename ID TITLE | Change the title |
| done ID / reopen ID | Finish or reopen an item. Finish the tasks before closing a goal. Reopen the goal before its tasks |
| repeat TASK_ID DAYS | Set a 1–365 day interval on an open dated task. Use 0 to disable |
| remove ID | Remove one item. Remove children before their parent |

For example, /planner plan research today Source review schedules question definition, collection, counterevidence and writing over four dates. The study and launch templates span a week. Each template runs in one transaction. Completing a recurring task records one cycle and advances the same item to the next scheduled date beyond today, skipping missed dates. Early completion advances by one interval. Turn recurrence off to finish permanently. Automation runs on confirmed actions. There is no background service, external calendar, notification, shell command or model-triggered mutation.

## Shared implementation and validation

The additive bezz_plan and bezz_plan_revision tables live in conversations.sqlite3. Every successful write rotates the board revision in the same transaction. A previous confirmation stays invalid even after undoing a change. Planner.run previews the requested changes and binds confirmation to the command, local date, board and proposed changes. Under a SQLite write lock it recomputes the plan and rejects stale previews. Local actions stay out of chat and provider prompts. The bridge exposes planner_items, planner_preview, planner_apply and local_skill. Existing knowledge_prepare and knowledge_send accept an optional skill field that is included in snapshot verification.

The release uses synthetic tests in tests/test_unified_assistant.py, the existing service and extension suites and the context benchmark. For desktop acceptance use an isolated installation, inspect the preview before applying a template, check the same tasks from the CLI, then compare local and reviewed skills on synthetic documents. Verify data isolation in a subsequent public question. Track desktop, live provider and cross-platform results separately.

The direct-answer agent now requests one OpenCode step per invocation to match the verified transport. The host still allows one additional authorized worker invocation for ordinary chat. Multi-step transcripts are rejected. Keep the agent template and its pinned digest together when updating.
