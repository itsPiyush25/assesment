import argparse
import json
import matplotlib.pyplot as plt
from generator import generate_instance
from solver import run_solver
import os

def run_benchmark(n, K, density, seed):
    """Generates an instance and runs the solver on it."""
    instance_dict = generate_instance(n, K, conflict_density=density, seed=seed)
    
    print(f"Running n={n}, K={K}, density={density}, seed={seed}...")
    result = run_solver(instance_dict)
    
    print(f"  Feasible: {result['feasible']}")
    if result['feasible']:
        print(f"  Penalty:  {result['penalty']:.2f}")
    else:
        print(f"  Reason:   {result['violation_reason']}")
    print(f"  Runtime:  {result['runtime_ms']} ms")
    
    return result

def main():
    parser = argparse.ArgumentParser(description="MSME Credit Pipeline Benchmarker")
    parser.add_argument("--n", type=int, help="Number of tasks")
    parser.add_argument("--K", type=int, help="Number of slots")
    parser.add_argument("--density", type=float, help="Conflict density")
    parser.add_argument("--seed", type=int, help="Random seed")
    parser.add_argument("--all", action="store_true", help="Run all benchmarks specified in the assignment")
    
    args = parser.parse_args()
    
    if args.all:
        benchmarks = [
            # Small instances
            (8, 3, 0.3, 1),
            (10, 4, 0.4, 2),
            (12, 4, 0.5, 3),
            # Medium instances
            (50, 8, 0.25, 10),
            (100, 10, 0.30, 11),
            (150, 12, 0.35, 12),
            # Stress instances
            (200, 15, 0.40, 20),
            (200, 5, 0.60, 21),
            (200, 20, 0.10, 22)
        ]
        
        results = []
        for n, K, density, seed in benchmarks:
            res = run_benchmark(n, K, density, seed)
            results.append({
                'n': n, 'K': K, 'density': density, 'seed': seed,
                'penalty': res['penalty'], 'runtime': res['runtime_ms'],
                'feasible': res['feasible']
            })
            
        # Plotting (Task 6 requires penalty vs n, runtime vs n)
        ns = [r['n'] for r in results]
        runtimes = [r['runtime'] for r in results]
        penalties = [r['penalty'] if r['feasible'] else 0 for r in results] # 0 or inf for infeasible
        
        os.makedirs("plots", exist_ok=True)
        
        plt.figure(figsize=(10, 5))
        plt.subplot(1, 2, 1)
        plt.scatter(ns, runtimes, color='blue')
        plt.title('Runtime vs n')
        plt.xlabel('n (Number of tasks)')
        plt.ylabel('Runtime (ms)')
        
        plt.subplot(1, 2, 2)
        # Filter out infeasible for penalty plot
        feasible_ns = [r['n'] for r in results if r['feasible']]
        feasible_pens = [r['penalty'] for r in results if r['feasible']]
        plt.scatter(feasible_ns, feasible_pens, color='red')
        plt.title('Penalty vs n (Feasible only)')
        plt.xlabel('n (Number of tasks)')
        plt.ylabel('Penalty')
        
        plt.tight_layout()
        plt.savefig('plots/benchmark_charts.png')
        print("Saved benchmark charts to plots/benchmark_charts.png")
        
    elif args.n and args.K and args.density and args.seed:
        run_benchmark(args.n, args.K, args.density, args.seed)
    else:
        print("Please provide --n, --K, --density, --seed OR use --all to run the full suite.")

if __name__ == '__main__':
    main()
