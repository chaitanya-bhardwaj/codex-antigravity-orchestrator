"""Build storage envelope; populated records require later lifecycle validators."""
from ..planning.models import fields, fail


COLLECTION_LIMITS = {'loops': 32, 'steps': 256, 'proposals': 128, 'effects': 256,
                     'checks': 256, 'reviews': 128, 'acceptances': 32}


def empty_build_state():
    return {name: {} for name in COLLECTION_LIMITS}


def validate_builds(state):
    build = state['build_state']
    fields(build, tuple(COLLECTION_LIMITS))
    for name, maximum in COLLECTION_LIMITS.items():
        records = build[name]
        if not isinstance(records, dict) or len(records) > maximum:
            fail('invalid_state', 'Invalid build record collection')
        # Do not accept arbitrary metadata before its provenance/lifecycle checks
        # exist. The schema envelope alone confers no real build capability.
        if records:
            fail('invalid_state', 'Populated build records are not supported yet')
