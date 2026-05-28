from dataclasses import dataclass
from typing import List, Tuple, Dict, Any

@dataclass
class TaskInstance:
    """Represents a single credit pipeline task."""
    id: str
    resources: List[float] # [CPU, RAM, GPU, Network]
    window: Tuple[int, int] # (lower_bound, upper_bound)
    weight: float

@dataclass
class ProblemInstance:
    """Represents the entire MSME Credit Pipeline Scheduling problem instance."""
    tasks: List[TaskInstance]
    conflicts: List[Tuple[int, int]] # List of (task_index, task_index)
    capacities: List[List[float]] # K slots, each with [CPU, RAM, GPU, Network]
    K: int

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProblemInstance':
        """Parses a dictionary (from JSON) into a ProblemInstance."""
        tasks = []
        for i, task_id in enumerate(data['tasks']):
            tasks.append(TaskInstance(
                id=task_id,
                resources=data['resources'][i],
                window=data['windows'][i],
                weight=data['weights'][i]
            ))
        
        return cls(
            tasks=tasks,
            conflicts=data['conflicts'],
            capacities=data['capacities'],
            K=data['K']
        )
