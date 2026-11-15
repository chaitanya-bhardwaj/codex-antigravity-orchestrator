"""Structured build/review wire schema, independent of investigation/planning."""


def response_schema():
    def obj(properties):
        return {'type': 'object', 'properties': properties,
                'required': list(properties), 'additionalProperties': False}

    def array(item):
        return {'type': 'array', 'items': item}

    def nullable(item):
        return {'anyOf': [item, {'type': 'null'}]}

    text = {'type': 'string'}
    texts = array(text)
    operation = obj({'kind': {'type': 'string', 'enum': ['write', 'delete']},
                     'path': text, 'expected_sha256': nullable(text), 'content': nullable(text)})
    criterion = obj({'criterion_id': text,
                     'outcome': {'type': 'string', 'enum': ['verified', 'failed', 'unverified']},
                     'evidence_ids': texts, 'reason': text})
    review = obj({'candidate_revision_digest': text, 'context_digest': text,
                  'check_set_digest': text,
                  'verdict': {'type': 'string', 'enum': ['accepted', 'changes-requested', 'blocked']},
                  'criterion_results': array(criterion), 'fixes': texts, 'limitations': texts})
    escalation = obj({'rejected_review_digest': text,
                      'decision': {'type': 'string', 'enum': ['continue', 'block']}, 'rationale': text})
    return obj({'schema_version': {'type': 'integer', 'enum': [1]},
                'step_id': text, 'task_id': text, 'revision_digest': text,
                'kind': {'type': 'string', 'enum': ['read', 'propose', 'check', 'ready',
                                                  'review', 'escalation', 'blocked']},
                'summary': text, 'read_paths': texts, 'operations': array(operation),
                'check_ids': texts, 'review': nullable(review), 'escalation': nullable(escalation)})


def probe_reply():
    """Fixed local canary, never project source, task acceptance or agent evidence."""
    return {'schema_version': 1, 'step_id': 'offline-capability-step',
            'task_id': 'offline-capability-task', 'revision_digest': '0' * 64,
            'kind': 'blocked', 'summary': 'Offline capability fixture; no project work',
            'read_paths': [], 'operations': [], 'check_ids': [], 'review': None,
            'escalation': None}
