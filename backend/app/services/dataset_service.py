from collections import Counter

from backend.app.repositories.dataset_repository import DatasetRepository
from backend.app.schemas.dataset import DatasetInventory


class DatasetService:
    """Provide dataset discovery and inventory information."""

    def __init__(
        self,
        repository: DatasetRepository | None = None,
    ) -> None:
        self.repository = repository or DatasetRepository()

    def get_inventory(self) -> DatasetInventory:
        records, unmatched_videos, unmatched_transcripts = (
            self.repository.discover_records()
        )

        category_counts = dict(Counter(record.category for record in records))

        return DatasetInventory(
            dataset_available=self.repository.dataset_dir.is_dir(),
            total_recordings=len(records),
            category_counts=category_counts,
            records=records,
            unmatched_videos=unmatched_videos,
            unmatched_transcripts=unmatched_transcripts,
        )
