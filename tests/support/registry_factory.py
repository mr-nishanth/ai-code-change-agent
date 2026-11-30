"""Registry service construction for tests. The worker builds its own graph in composition."""

from ai_code_change_agent.application.git_providers.ports import GitProviderRegistry
from ai_code_change_agent.application.repositories.service import RepositoryRegistryService
from ai_code_change_agent.composition import registry_uow_factory
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.aws import AwsClients


def build_registry_service(
    settings: Settings, aws: AwsClients, providers: GitProviderRegistry | None = None
) -> RepositoryRegistryService:
    return RepositoryRegistryService(registry_uow_factory(settings, aws), providers=providers)
