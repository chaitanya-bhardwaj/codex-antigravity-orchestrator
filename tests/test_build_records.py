"""Pure structural adversaries for the prepared-loop/effect foundation."""
import copy
import os
import unittest

from duet.builds.policy import criterion_ids, normalize
from duet.planning.models import PlanningError, digest
from duet.workspaces.models import repository_header, repository_receipt


class BuildRecordTests(unittest.TestCase):
    def test_criterion_identity_binds_order_text_and_task(self):
        task = {'id': 'T1', 'acceptance_criteria': ['same', 'same']}
        first = criterion_ids(task)
        self.assertNotEqual(first[0], first[1])
        self.assertNotEqual(first, criterion_ids({**task, 'id': 'T2'}))
        self.assertNotEqual(first, criterion_ids({**task, 'acceptance_criteria': ['changed', 'same']}))

    def test_policy_rejects_caps_aliases_and_executable_input(self):
        base = {'read_paths': ['main.py'], 'checks': [], 'execution_policy': 'static'}
        for change in ({'read_paths': ['main.py', 'MAIN.py']}, {'read_paths': ['x'] * 33},
                       {'context_limit': 1048577}, {'check_seconds': 121}, {'agent_seconds': 0},
                       {'argv': ['python']}, {'checks': ['python-syntax-v1'] * 2}):
            with self.subTest(change=change), self.assertRaises(PlanningError):
                normalize({**base, **change})

    def test_indexed_header_requires_unique_bounded_full_tokens(self):
        base = {'version': 2, 'kind': 'duet-repository', 'repository_id': '1' * 32,
            'common_git_dir': os.path.abspath('example'), 'object_format': 'sha1',
            'created_at': 'fixture', 'created_by_session': 'session', 'created_by_operation': 'operation',
            'receipt_tokens': []}
        self.assertEqual(repository_header(base), base)
        for tokens in (None, ['a' * 64, 'a' * 64], ['short'], [{}], ['a'*64] * 1025):
            with self.subTest(tokens_type=type(tokens).__name__), self.assertRaises(PlanningError):
                repository_header({**base, 'receipt_tokens': tokens})
        legacy = {key: value for key, value in base.items() if key != 'receipt_tokens'} | {'version': 1}
        self.assertEqual(repository_header(legacy), legacy)

    def test_build_receipt_cannot_claim_a_git_profile_or_unproven_completion(self):
        receipt = {'version': 1, 'repository_id': '1'*32, 'session_id': 'session',
            'session_root': os.path.abspath('session'), 'workspace_id': '2'*32,
            'operation_id': 'operation', 'request_digest': 'a'*64, 'intent_digest': 'b'*64,
            'kind': 'check', 'phase': 'intent', 'status': 'pending',
            'expected_resources': {'loop_id': '3'*32, 'authority_digest': 'c'*64, 'policy_digest': 'd'*64,
                'payload': {'check_id': 'python-syntax-v1', 'definition_digest': 'e'*64,
                            'revision_digest': 'f'*64}}, 'process_state': 'not_started',
            'process_evidence': {}, 'result_digest': None, 'updated_at': 'fixture'}
        receipt['token'] = digest({key: receipt[key] for key in ('session_id', 'operation_id', 'request_digest')})
        self.assertEqual(repository_receipt(receipt), receipt)
        for change in ({'status': 'completed', 'result_digest': '0'*64}, {'status': 'no_change', 'result_digest': '0'*64},
                       {'process_state': 'stopped'}, {'expected_resources': {}},
                       {'process_state': 'may_run', 'process_evidence': {
                            'command_id': '4'*32, 'command_digest': 'a'*64, 'executable_digest': 'b'*64,
                            'runner': 'duet-native-v1', 'profile': 'workspace-git-v1'}}):
            with self.subTest(change=change), self.assertRaises(PlanningError):
                repository_receipt({**copy.deepcopy(receipt), **change})
