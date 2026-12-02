"""Planning pipeline assembled from explicit, independently usable phases."""
from .pipeline import PlanningPipeline

# Import compatibility for the former planning mixin; execution uses composition.
WorkflowPlanning = PlanningPipeline
__all__ = ["PlanningPipeline", "WorkflowPlanning"]
