"""Legacy module paths for existing clients and serialized Python types.

Only the explicit names below are redirected. Internal code uses canonical
imports. Returning the canonical module preserves class identity and patching
through old paths without eager imports or a second implementation per module.
"""
from importlib import import_module
from importlib.abc import Loader, MetaPathFinder
from importlib.util import spec_from_loader
import sys

LEGACY_MODULES = {
    'procurement_poc.agent_profiles': 'procurement_poc.storage.agent_profiles',
    'procurement_poc.capability_scope': 'procurement_poc.catalog.scope',
    'procurement_poc.checkpoint': 'procurement_poc.storage.checkpoint',
    'procurement_poc.credentials': 'procurement_poc.storage.credentials',
    'procurement_poc.demo_recipients': 'procurement_poc.domain.demo_recipients',
    'procurement_poc.evidence_contract': 'procurement_poc.domain.evidence_contract',
    'procurement_poc.generic_catalog': 'procurement_poc.catalog.research',
    'procurement_poc.intake_profiles': 'procurement_poc.domain.intake_profiles',
    'procurement_poc.model_config': 'procurement_poc.storage.model_config',
    'procurement_poc.model_runtime': 'procurement_poc.integrations.model_runtime',
    'procurement_poc.models': 'procurement_poc.catalog.models',
    'procurement_poc.procurement_contracts': 'procurement_poc.domain.contracts',
    'procurement_poc.procurement_distribution': 'procurement_poc.domain.distribution',
    'procurement_poc.procurement_gpu': 'procurement_poc.domain.gpu',
    'procurement_poc.procurement_qualification': 'procurement_poc.domain.qualification',
    'procurement_poc.procurement_reporting': 'procurement_poc.domain.reporting',
    'procurement_poc.procurement_requirements': 'procurement_poc.domain.requirements',
    'procurement_poc.public_sources': 'procurement_poc.integrations.public_sources',
    'procurement_poc.quote_repository': 'procurement_poc.storage.quote_repository',
    'procurement_poc.registry': 'procurement_poc.catalog.hub',
    'procurement_poc.requirement_policy': 'procurement_poc.domain.requirement_policy',
    'procurement_poc.research_contracts': 'procurement_poc.domain.research_contracts',
    'procurement_poc.research_evidence': 'procurement_poc.domain.research_evidence',
    'procurement_poc.rfp_constraints': 'procurement_poc.domain.rfp_constraints',
    'procurement_poc.rfp_document': 'procurement_poc.domain.rfp_document',
    'procurement_poc.rfp_evidence': 'procurement_poc.domain.rfp_evidence',
    'procurement_poc.sqlite_utils': 'procurement_poc.storage.sqlite_utils',
    'procurement_poc.supplier_fit': 'procurement_poc.domain.supplier_fit',
    'procurement_poc.trace_memory': 'procurement_poc.storage.trace_memory',
    'procurement_poc.trace_store': 'procurement_poc.storage.trace_store',
    'procurement_poc.web_search': 'procurement_poc.integrations.web_search',
    'procurement_poc.workflow.approvals': 'procurement_poc.workflow.human.approvals',
    'procurement_poc.workflow.clarification': 'procurement_poc.workflow.human.clarification',
    'procurement_poc.workflow.dispatch': 'procurement_poc.workflow.execution.dispatch',
    'procurement_poc.workflow.gate_context': 'procurement_poc.workflow.human.gate_context',
    'procurement_poc.workflow.planning_commit': 'procurement_poc.workflow.planning.commit',
    'procurement_poc.workflow.planning_context': 'procurement_poc.workflow.planning.context',
    'procurement_poc.workflow.planning_model': 'procurement_poc.workflow.planning.model',
    'procurement_poc.workflow.planning_review': 'procurement_poc.workflow.planning.review',
    'procurement_poc.workflow.planning_types': 'procurement_poc.workflow.planning.contracts',
    'procurement_poc.workflow.revision': 'procurement_poc.workflow.human.revision',
    'procurement_poc.workflow.state': 'procurement_poc.workflow.execution.state',
    'procurement_poc.workflow.worker': 'procurement_poc.workflow.execution.worker',
}


class _LegacyModuleLoader(Loader):
    def __init__(self, target: str) -> None:
        self.target = target

    def create_module(self, spec):
        return None

    def exec_module(self, module) -> None:
        sys.modules[module.__name__] = import_module(self.target)


class _LegacyModuleFinder(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        canonical = LEGACY_MODULES.get(fullname)
        if canonical is None:
            return None
        return spec_from_loader(fullname, _LegacyModuleLoader(canonical))


def install_legacy_imports() -> None:
    if not any(isinstance(finder, _LegacyModuleFinder) for finder in sys.meta_path):
        sys.meta_path.insert(0, _LegacyModuleFinder())
