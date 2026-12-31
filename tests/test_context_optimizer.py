"""No GPT or private data required: inspect the exact prompts sent by the host."""
import json
from pathlib import Path
import tempfile
import unittest
from bezzbrainos.runtime.context_optimizer import select_context, SEARCH_WINDOW, MAX_HISTORY
from bezzbrainos.runtime.core import Core, Blocked, make_prompt, prepare_prompts, MAX_PROMPT, PYTHON
from bezzbrainos.runtime.model_registry import MODELS
from tests.test_bezz_core import FakeAdapter
from tests.test_model_router import frame


def turn(q,a):
    return {'question':q,'answer':a}


def context(prompt):
    return json.loads(prompt.split(' Context and current request (JSON): ',1)[1])


# Fictional, unrelated topics; test the actual referent rather than model prose.
MIXED = [turn('Design a distributed reservation system.', 'QUORUM_MARKER: a quorum commits reservations.'),
         turn('Explain opportunity cost.', 'COST_MARKER: foregone alternative.'),
         turn('Evaluate a B2B SaaS launch strategy.', 'PILOT_MARKER: validate demand with a paid pilot before building.')]


class SelectionTests(unittest.TestCase):
    def test_generic_summary_focuses_latest_subject(self):
        prompt,omitted=make_prompt('Summarize your proposal in three sentences.', MIXED, ['terra','sol'])
        ctx=context(prompt)
        self.assertEqual(ctx['context_mode'],'latest_focus')
        self.assertEqual(ctx['most_recent_turn']['assistant'],MIXED[-1]['answer'])
        self.assertEqual(ctx['older_context'],[])
        self.assertEqual(omitted,2)
        self.assertNotIn('QUORUM_MARKER',prompt)

    def test_italian_generic_followup(self):
        ctx=context(make_prompt('Riassumi la tua proposta in tre frasi.',MIXED,['sol'])[0])
        self.assertEqual(ctx['context_mode'],'latest_focus')
        self.assertEqual(ctx['older_context'],[])

    def test_generic_example_does_not_retrieve_irrelevant_topic(self):
        hist=[turn('Give a practical example of a reservation.', 'UNRELATED_MARKER'),MIXED[-1]]
        ctx=context(make_prompt('Give a practical example.',hist,['sol'])[0])
        self.assertEqual(ctx['context_mode'],'latest_focus')
        self.assertEqual(ctx['older_context'],[])

    def test_explicit_return_to_older_topic(self):
        prompt,omitted=make_prompt('Summarize the distributed reservation system.',MIXED,['terra','sol'])
        ctx=context(prompt)
        self.assertIn('QUORUM_MARKER',prompt)
        self.assertNotIn('COST_MARKER',prompt)
        self.assertEqual(ctx['older_context'][0]['turn_number'],1)
        self.assertEqual(omitted,1)

    def test_older_topic_outside_last_eight_is_retrieved(self):
        hist=[MIXED[0]]+[turn('Unrelated topic '+str(i),'Other answer.') for i in range(12)]
        ctx=context(make_prompt('Explain the reservation quorum.',hist,['sol'])[0])
        self.assertEqual(ctx['older_context'][0]['turn_number'],1)
        self.assertIn('QUORUM_MARKER',ctx['older_context'][0]['assistant'])

    def test_chained_followup_preserves_predecessor(self):
        hist=MIXED+[turn('Summarize your proposal.','Start with paid validation.')]
        ctx=context(make_prompt('Give an example.',hist,['sol'])[0])
        self.assertEqual(ctx['older_context'][-1]['assistant'],MIXED[-1]['answer'])
        self.assertEqual(ctx['most_recent_turn']['assistant'],'Start with paid validation.')

    def test_broad_request_retains_bounded_recent_window(self):
        hist=[turn('Topic '+str(i),'Answer '+str(i)) for i in range(12)]
        ctx=context(make_prompt('Summarize the entire conversation.',hist,['sol'])[0])
        self.assertEqual(ctx['context_mode'],'broad_recent')
        self.assertEqual(len(ctx['older_context'])+1,MAX_HISTORY)
        self.assertEqual(ctx['omitted_turns'],4)
        self.assertEqual(ctx['older_context'][0]['turn_number'],5)

    def test_oversized_newest_answer_is_never_replaced_by_stale_topic(self):
        hist=[MIXED[0],turn('Recent topic','BEGIN_NEWEST '+('\\"\n'*9000)+' END_NEWEST')]
        prompt,_,plan=prepare_prompts('Summarize your answer.',hist,['sol'])
        ctx=context(prompt)
        self.assertLessEqual(len(prompt),MAX_PROMPT)
        self.assertNotIn('\n',prompt)
        self.assertNotIn('QUORUM_MARKER',prompt)
        self.assertEqual(plan.clipped,1)
        self.assertEqual(ctx['most_recent_turn']['user'],'Recent topic')
        self.assertIn('BEGIN_NEWEST',ctx['most_recent_turn']['assistant_excerpt'])
        self.assertIn('END_NEWEST',ctx['most_recent_turn']['assistant_excerpt'])
        self.assertGreater(ctx['most_recent_turn']['omitted_answer_chars'],0)
        self.assertEqual(ctx['older_context'],[])

    def test_oversized_question_in_latest_turn_blocks_not_stale_fallback(self):
        with self.assertRaises(Blocked):
            make_prompt('Summarize your answer.',[turn('q'*12000,'a')],['sol'])

    def test_empty_history_and_serialization(self):
        prompt,omitted=make_prompt('Explain "quotes" and \\ backslashes.\nExample.',[],[])
        ctx=context(prompt)
        self.assertEqual(ctx['request'],'Explain "quotes" and \\ backslashes.\nExample.')
        self.assertIsNone(ctx['most_recent_turn']);self.assertEqual(ctx['older_context'],[])
        self.assertEqual(omitted,0);self.assertNotIn('\n',prompt)

    def test_router_and_worker_receive_identical_context(self):
        router,worker,plan=prepare_prompts('Summarize the distributed reservation system.',MIXED,['terra','sol'])
        self.assertEqual(context(router),context(worker))
        self.assertLessEqual(max(len(router),len(worker)),MAX_PROMPT)
        self.assertEqual(plan.included+plan.omitted,len(MIXED))

    def test_search_is_bounded_and_reports_omission(self):
        hist=[MIXED[0]]+[turn('Other topic '+str(i),'Other answer.') for i in range(SEARCH_WINDOW+3)]
        ctx=context(make_prompt('Explain the reservation quorum.',hist,['sol'])[0])
        self.assertEqual(ctx['older_context'],[])
        self.assertEqual(ctx['omitted_turns'],len(hist)-1)


class CoreContextTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)/'data';self.adapter=FakeAdapter();self.core=Core(self.data,self.adapter)
        self.key=self.core.new();self.core.consent(self.key,True,'sol',confirmed=True)

    def seed(self):
        for t in MIXED:
            self.core.memory.append(self.key,t['question'],t['answer'],'cloud',MODELS['luna'],1,cloud_context='bezz_public_cloud')

    def test_actual_session_saas_summary_after_older_architecture(self):
        self.seed();self.adapter.answers=['BEZZ_ANSWER_V1 Paid pilot first.']
        r=self.core.ask(self.key,'Summarize your proposal in three sentences.')
        self.assertEqual(r.calls,(MODELS['luna'],))
        self.assertEqual(r.text,'Paid pilot first.')
        self.assertEqual(r.context_mode,'latest_focus');self.assertEqual(r.included_turns,1);self.assertEqual(r.omitted_turns,2)
        prompt=self.adapter.calls[-1][1]
        self.assertIn('PILOT_MARKER',prompt);self.assertNotIn('QUORUM_MARKER',prompt)
        self.assertEqual(r.prompt_chars,(len(prompt),))
        self.assertEqual(len(self.core.memory.history(self.key)),4)
        self.assertEqual(self.core.budget()['calls_started'],1)

    def test_escalation_preserves_same_selection_and_next_prompt_reselects(self):
        self.seed();self.adapter.answers=[frame(),'Advanced proposal.','Summary.']
        r=self.core.ask(self.key,'Analyze difficult reservation consistency trade-offs.')
        self.assertEqual(r.calls,(MODELS['luna'],MODELS['sol']))
        self.assertEqual(context(self.adapter.calls[0][1]),context(self.adapter.calls[1][1]))
        self.assertEqual(r.prompt_chars,tuple(len(p) for _,p in self.adapter.calls))
        r=self.core.ask(self.key,'Summarize your proposal in three sentences.')
        self.assertEqual(r.calls,(MODELS['luna'],))
        self.assertEqual(context(self.adapter.calls[-1][1])['most_recent_turn']['assistant'],'Advanced proposal.')
        self.assertEqual(self.core.budget()['calls_started'],3)

    def test_older_restricted_turn_is_not_bypassed_by_context_selection(self):
        self.core.memory.append(self.key,'Private facts','RESTRICTED_MARKER','local',PYTHON,0)
        self.seed()
        r=self.core.ask(self.key,'Summarize your proposal.')
        self.assertEqual(r.isolated_turns,1)
        self.assertIn('PILOT_MARKER',self.adapter.calls[-1][1]);self.assertNotIn('RESTRICTED_MARKER',self.adapter.calls[-1][1])
        self.core.public_boundary(self.key,confirmed=True)
        self.core.ask(self.key,'Explain MVC.')
        self.assertNotIn('RESTRICTED_MARKER',self.adapter.calls[-1][1]);self.assertEqual(context(self.adapter.calls[-1][1])['older_context'],[])

    def test_reopened_session_keeps_full_history(self):
        self.seed();reopened=Core(self.data,self.adapter)
        self.assertEqual(reopened.active(),self.key)
        reopened.ask(self.key,'Summarize the distributed reservation system.')
        self.assertIn('QUORUM_MARKER',self.adapter.calls[-1][1])
        self.assertEqual(len(reopened.memory.history(self.key)),4)
