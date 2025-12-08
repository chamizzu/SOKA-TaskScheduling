import random
from collections import namedtuple

VM = namedtuple('VM', ['name', 'ip', 'cpu_cores', 'ram_gb'])
Task = namedtuple('Task', ['id', 'name', 'index', 'cpu_load', 'ram_mb'])


# =====================================================
# COST FUNCTION — Menghitung waktu eksekusi terbesar (makespan)
# =====================================================
def calculate_estimated_makespan(solution: dict, tasks_dict: dict, vms_dict: dict) -> float:
    vm_loads = {vm.name: 0.0 for vm in vms_dict.values()}
    
    for task_id, vm_name in solution.items():
        task = tasks_dict[task_id]
        vm = vms_dict[vm_name]
        vm_loads[vm_name] += task.cpu_load / vm.cpu_cores
        
    return max(vm_loads.values())


# =====================================================
# ⬇️ IMPROVED ROUND ROBIN + LOCAL SEARCH
# =====================================================
def round_robin(tasks: list[Task], vms: list[VM], iterations: int = 50):
    print("Menjalankan Round Robin + Local Search ...")

    vms_dict = {vm.name: vm for vm in vms}
    tasks_dict = {task.id: task for task in tasks}

    vm_names = list(vms_dict.keys())
    task_ids = [task.id for task in tasks]
    vm_count = len(vm_names)

    # =====================
    # 1. Solusi Awal: Round Robin
    # =====================
    solution = {}
    idx = 0

    for task_id in task_ids:
        solution[task_id] = vm_names[idx]
        idx = (idx + 1) % vm_count

    best_solution = solution.copy()
    best_cost = calculate_estimated_makespan(best_solution, tasks_dict, vms_dict)

    # =====================
    # 2. Optimization loop
    # =====================
    for _ in range(iterations):
        trial = best_solution.copy()

        # swap 2 task randomly
        t1, t2 = random.sample(task_ids, 2)
        trial[t1], trial[t2] = trial[t2], trial[t1]

        cost = calculate_estimated_makespan(trial, tasks_dict, vms_dict)

        # improve
        if cost < best_cost:
            best_cost = cost
            best_solution = trial

    print(f"[DONE] Best Makespan: {best_cost:.4f}")
    return best_solution
