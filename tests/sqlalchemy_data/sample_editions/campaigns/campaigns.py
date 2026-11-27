from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Protocol

from snakeboot.data import Column, CrudRepository, Id, entity


@entity("campaign")
@dataclass
class CampaignRecord:
    campaign_id: Annotated[str, Id(), Column(length=36)]
    name: Annotated[str, Column(length=200)]
    measured_at: datetime | None = None


class CampaignRecords(CrudRepository[CampaignRecord, str], Protocol):
    """The measurement campaigns."""
