"""Kranth — stress-test ideas with hundreds of AI personas.

The whole surface is two clients:

  >>> from kranth import Kranth
  >>> client = Kranth(api_key="kr_live_…")
  >>> sim = client.sims.create(
  ...     idea_text="Launch a paid Rust newsletter.",
  ...     persona_count=50,
  ...     model_id="claude-sonnet-4-6",
  ... )
  >>> for event in client.sims.stream(sim.sim_id):
  ...     print(event.kind, event.data)

  >>> from kranth import AsyncKranth
  >>> async with AsyncKranth(api_key="kr_live_…") as client:
  ...     models = await client.models.list()
"""

from kranth._async import AsyncKranth
from kranth._client import Kranth
from kranth._errors import (
    KranthAPIError,
    KranthAuthError,
    KranthError,
    KranthPaymentRequired,
    KranthRateLimited,
    KranthValidationError,
)
from kranth._models import (
    ApiKey,
    CreateApiKeyResponse,
    CreateSimResponse,
    ListSimsResponse,
    Me,
    ModelInfo,
    SimEvent,
    SimSummary,
    Usage,
    VerdictReport,
)

__all__ = [
    "Kranth",
    "AsyncKranth",
    "KranthError",
    "KranthAPIError",
    "KranthAuthError",
    "KranthValidationError",
    "KranthPaymentRequired",
    "KranthRateLimited",
    "ApiKey",
    "CreateApiKeyResponse",
    "CreateSimResponse",
    "ListSimsResponse",
    "Me",
    "ModelInfo",
    "SimEvent",
    "SimSummary",
    "Usage",
    "VerdictReport",
]

__version__ = "0.1.0"
