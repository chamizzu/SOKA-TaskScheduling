# fcfs_algorithm.py

from typing import List, Dict, NamedTuple

# Definisi struktur data
VM = NamedTuple('VM', [('name', str), ('ip', str), ('cpu_cores', int), ('ram_gb', int)])
Task = NamedTuple('Task', [('id', int), ('name', str), ('index', int), ('cpu_load', float)])

def fcfs_schedule(tasks: List[Task], vms: List[VM]) -> Dict[int, str]:
    """
    Algoritma FCFS: 
    Menugaskan task ke VM yang memiliki slot waktu (finish time) paling awal.
    """
    print(f"Memulai penjadwalan FCFS untuk {len(tasks)} tugas...")

    assignments: Dict[int, str] = {}
    
    # Melacak kapan setiap core di setiap VM akan selesai bekerja (awalnya 0.0)
    vm_core_finish_times = {vm.name: [0.0] * vm.cpu_cores for vm in vms}
    vms_dict = {vm.name: vm for vm in vms}

    for task in tasks:
        best_vm_name = None
        earliest_finish_time = float('inf')

        # 1. Cari VM mana yang punya core paling cepat kosong
        for vm in vms:
            current_vm_cores = vm_core_finish_times[vm.name]
            min_finish_in_vm = min(current_vm_cores) # Waktu tercepat core kosong di VM ini

            if min_finish_in_vm < earliest_finish_time:
                earliest_finish_time = min_finish_in_vm
                best_vm_name = vm.name
        
        # 2. Tugaskan task ke VM tersebut
        assignments[task.id] = best_vm_name

        # 3. Update waktu sibuk VM tersebut
        # Estimasi durasi = Load / Jumlah Core (sesuai rumus tugas)
        execution_duration = task.cpu_load / vms_dict[best_vm_name].cpu_cores
        
        # Tambahkan durasi ke core yang paling cepat kosong tadi
        vm_cores = vm_core_finish_times[best_vm_name]
        earliest_core_idx = vm_cores.index(min(vm_cores)) 
        vm_cores[earliest_core_idx] += execution_duration

    print("Penjadwalan FCFS selesai.")
    return assignments 