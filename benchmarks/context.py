"""Synthetic context-size sample; no model, database or network calls."""
import json
from bezzbrainos.runtime.core import make_prompt
history = [
 {'question':'Design a distributed reservation system.', 'answer':('Use a consensus-backed partition leader. Allocate only after a quorum has committed a capacity-checked reservation. Fence previous leaders after election. Recover committed operations from a durable log. ' * 10).strip()},
 {'question':'Explain opportunity cost.', 'answer':('Opportunity cost is the value of the next best alternative forgone. A student choosing a course rather than a concert gives up the enjoyment of the concert. Compare benefits, not just cash costs. ' * 6).strip()},
 {'question':'Explain dependency injection in Java.', 'answer':('Constructor injection makes dependencies explicit. A service accepts a repository interface and the caller supplies an implementation. Tests can pass a fake repository. ' * 7).strip()},
 {'question':'Evaluate a B2B SaaS launch strategy.', 'answer':('Validate willingness to pay through a small paid pilot. Preserve cash by delivering manually before building software. Interview prospective buyers, cap the weekly workload and define success criteria. ' * 8).strip()},
]
if __name__ == '__main__':
    for q in ['Summarize your proposal in three sentences.','Give a practical example.','Summarize the distributed reservation system.','Summarize the entire conversation.']:
     prompt,omitted=make_prompt(q,history,['terra','sol'])
     print(json.dumps({'request':q,'prompt_chars':len(prompt),'included_turns':len(history)-omitted}))
