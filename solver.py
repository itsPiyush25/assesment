import time
from typing import Dict, Any, Tuple
from models import ProblemInstance

class PipelineScheduler:
    """
    Core solver class for the MSME Credit Pipeline Scheduling problem.
    """
    def __init__(self, instance: ProblemInstance):
        self.instance = instance

    def calculate_penalty(self, assignment: Dict[str, int]) -> float:
        """
        Calculates the objective function penalty P(σ).
        
        Extends P_base with a load imbalance penalty term to encourage
        balanced resource utilization across slots. This addresses the
        operational concern of having one slot overloaded while others
        are underloaded, which can lead to bottlenecks and inefficient
        resource usage in the ScoreMe platform.
        
        The penalty includes:
        1. P_base: weighted sum of slot assignments (delay cost)
        2. P_imbalance: variance in resource utilization across slots
        
        Returns:
            Total penalty as a float
        """
        # P_base: sum of w(t_i) * sigma(t_i)
        p_base = sum(
            task.weight * assignment[task.id] 
            for task in self.instance.tasks
        )
        
        # P_imbalance: penalty for load imbalance across slots
        # Calculate utilization for each slot and each resource dimension
        num_slots = self.instance.K
        num_dimensions = len(self.instance.capacities[0]) if self.instance.capacities else 0
        
        # Initialize utilization arrays: [slot][dimension]
        slot_utilizations = [[0.0 for _ in range(num_dimensions)] 
                           for _ in range(num_slots)]
        
        # Sum up resource usage for each slot
        for task in self.instance.tasks:
            slot_idx = assignment[task.id]
            for dim in range(num_dimensions):
                slot_utilizations[slot_idx][dim] += task.resources[dim]
        
        # Calculate variance of utilization for each dimension
        imbalance_penalty = 0.0
        lambda_imbalance = 1.0  # Weighting factor for imbalance penalty
        
        for dim in range(num_dimensions):
            # Calculate utilization ratio for each slot in this dimension
            utilizations = []
            for slot in range(num_slots):
                capacity = self.instance.capacities[slot][dim]
                if capacity > 0:
                    utilization = slot_utilizations[slot][dim] / capacity
                else:
                    utilization = 0.0  # Avoid division by zero
                utilizations.append(utilization)
            
            # Calculate variance of utilizations
            if len(utilizations) > 1:
                mean_util = sum(utilizations) / len(utilizations)
                variance = sum((u - mean_util) ** 2 for u in utilizations) / len(utilizations)
                imbalance_penalty += variance
        
        # Combine base penalty and imbalance penalty
        # Scale imbalance penalty to be comparable to base penalty
        # Base penalty is roughly on the order of sum(weights) * K/2
        total_weight = sum(task.weight for task in self.instance.tasks)
        base_scale = total_weight * num_slots / 2.0 if total_weight > 0 else 1.0
        
        # Normalize imbalance penalty by base scale
        if base_scale > 0:
            normalized_imbalance = imbalance_penalty / base_scale
        else:
            normalized_imbalance = imbalance_penalty
            
        custom_penalty = lambda_imbalance * normalized_imbalance
        
        return p_base + custom_penalty

    def solve(self) -> Tuple[bool, Dict[str, int], str]:
        """
        Executes the scheduling algorithm to find a valid assignment.
        
        Implements Weighted SLA-Aware First-Fit Decreasing (WSA-FFD) algorithm:
        1. Sort tasks by descending weight (priority) and ascending SLA window width
        2. For each task in order, assign to the earliest feasible slot that:
           - Lies within the task's SLA window
           - Has no conflicts with already-assigned tasks in the slot
           - Has sufficient resources in all dimensions
        3. If any task cannot be assigned, declare infeasibility
        
        Returns:
            Tuple containing:
            - is_feasible (bool)
            - assignment (Dict[str, int]): Mapping of task_id to slot index. Empty if infeasible.
            - violation_reason (str): Reason for infeasibility, empty if feasible.
        """
        # Initialize empty assignment
        assignment = {}
        
        # Create list of tasks with their indices for sorting
        indexed_tasks = [(i, task) for i, task in enumerate(self.instance.tasks)]
        
        # Sort tasks by:
        # 1. Descending weight (higher priority first)
        # 2. Ascending SLA window width (tighter windows first)
        # 3. Task index as tiebreaker
        indexed_tasks.sort(
            key=lambda x: (-x[1].weight, 
                          (x[1].window[1] - x[1].window[0]), 
                          x[0])
        )
        
        # Track which tasks are assigned to which slots for conflict checking
        slot_assignments: Dict[int, List[str]] = {slot: [] for slot in range(self.instance.K)}
        
        # Process each task in sorted order
        for task_idx, task in indexed_tasks:
            assigned = False
            
            # Try slots in order (earliest first to minimize delay)
            for slot in range(task.window[0], min(task.window[1] + 1, self.instance.K)):
                # Check if slot is within SLA window
                if slot < task.window[0] or slot > task.window[1]:
                    continue
                
                # Check resource capacity
                sufficient_resources = True
                for dim in range(len(task.resources)):
                    # Calculate current usage in this slot for this dimension
                    current_usage = 0.0
                    for assigned_task_id in slot_assignments[slot]:
                        # Find the task object for this assigned task
                        assigned_task = next(
                            (t for t in self.instance.tasks if t.id == assigned_task_id), 
                            None
                        )
                        if assigned_task:
                            current_usage += assigned_task.resources[dim]
                    
                    # Check if adding this task would exceed capacity
                    if current_usage + task.resources[dim] > self.instance.capacities[slot][dim]:
                        sufficient_resources = False
                        break
                
                if not sufficient_resources:
                    continue
                
                # Check conflicts with already-assigned tasks in this slot
                conflict_free = True
                for assigned_task_id in slot_assignments[slot]:
                    # Check if this task conflicts with the assigned task
                    task_pair = (task_idx, self.instance.tasks.index(
                        next(t for t in self.instance.tasks if t.id == assigned_task_id)
                    )) if task_idx < self.instance.tasks.index(
                        next(t for t in self.instance.tasks if t.id == assigned_task_id)
                    ) else (
                        self.instance.tasks.index(
                            next(t for t in self.instance.tasks if t.id == assigned_task_id)
                        ), task_idx
                    )
                    
                    # Check if this pair is in the conflicts list
                    if task_pair in self.instance.conflicts or (
                        task_pair[1], task_pair[0]) in self.instance.conflicts:
                        conflict_free = False
                        break
                
                if conflict_free:
                    # Assign task to this slot
                    assignment[task.id] = slot
                    slot_assignments[slot].append(task.id)
                    assigned = True
                    break
            
            # If we couldn't assign this task, the instance is infeasible
            if not assigned:
                return (
                    False, 
                    {}, 
                    f"Task {task.id} cannot be assigned to any slot without violating constraints"
                )
        
        # If we successfully assigned all tasks, return the assignment
        return (True, assignment, "")

def run_solver(instance_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Wrapper function used by the benchmark runner.
    Takes a dictionary (from JSON), runs the solver, and returns the result dictionary.
    """
    start_time = time.time()
    
    # Parse the instance
    problem_instance = ProblemInstance.from_dict(instance_dict)
    
    # Run the solver
    scheduler = PipelineScheduler(problem_instance)
    feasible, assignment, violation_reason = scheduler.solve()
    
    # Calculate penalty if feasible
    penalty = scheduler.calculate_penalty(assignment) if feasible else float('inf')
    
    runtime_ms = int((time.time() - start_time) * 1000)
    
    # Required output format from the assignment
    return {
        "assignment": assignment,
        "penalty": penalty,
        "runtime_ms": runtime_ms,
        "feasible": feasible,
        "violation_reason": violation_reason if not feasible else ""
    }
