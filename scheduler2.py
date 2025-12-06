import asyncio
import httpx
import time
from datetime import datetime
import csv
import pandas as pd
import sys
import os
from collections import namedtuple
from dotenv import load_dotenv 
from fcfs_algorithm import fcfs_schedule

load_dotenv() 

# Safety Check: Pastikan IP tidak kosong agar tidak error "None"
if not os.getenv("VM1_IP"):
    print("❌ [CRITICAL ERROR] File .env tidak terbaca atau kosong!")
    print("   Solusi: Buat file bernama .env dan isi dengan IP Server.")
    sys.exit(1)

# Ambil Data dari .env (Bukan ditulis langsung, lebih aman)
VM_SPECS = {
    'vm1': {'ip': os.getenv("VM1_IP"), 'cpu': 1, 'ram_gb': 1},
    'vm2': {'ip': os.getenv("VM2_IP"), 'cpu': 2, 'ram_gb': 2},
    'vm3': {'ip': os.getenv("VM3_IP"), 'cpu': 4, 'ram_gb': 4},
    'vm4': {'ip': os.getenv("VM4_IP"), 'cpu': 8, 'ram_gb': 4},
}

VM_PORT = 5000

VM = namedtuple('VM', ['name', 'ip', 'cpu_cores', 'ram_gb'])
Task = namedtuple('Task', ['id', 'name', 'index', 'cpu_load'])


def get_task_load(index: int):
    return (index * index * 10000)

def load_tasks(dataset_path: str) -> list[Task]:
    if not os.path.exists(dataset_path):
        print(f"❌ Error: File '{dataset_path}' tidak ada!", file=sys.stderr)
        sys.exit(1)
        
    tasks = []
    with open(dataset_path, 'r') as f:
        for i, line in enumerate(f):
            try:
                line_content = line.strip()
                if not line_content: continue 
                index = int(line_content)
                tasks.append(Task(
                    id=i, 
                    name=f"task-{index}-{i}", 
                    index=index, 
                    cpu_load=get_task_load(index)
                ))
            except ValueError: continue
            
    print(f"✅ Berhasil memuat {len(tasks)} tugas dari {dataset_path}")
    return tasks

async def execute_task_on_vm(task: Task, vm: VM, client: httpx.AsyncClient, 
                             vm_semaphore: asyncio.Semaphore, results_list: list):
    
    url = f"http://{vm.ip}:{VM_PORT}/task/{task.index}"
    task_start = None
    task_end = None
    task_exec_time = -1.0
    
    t0 = time.monotonic()
    
    try:
        async with vm_semaphore:
            task_wait_time = time.monotonic() - t0
            # Print Info Pengiriman
            print(f"[{vm.name}] ➡️ Mengirim {task.name} ke {vm.ip}...")
            
            t_start = time.monotonic()
            task_start = datetime.now()
            
            # Timeout 600 detik (10 Menit) - Aman untuk tugas berat/internet lemot
            response = await client.get(url, timeout=600.0)
            response.raise_for_status()
            
            task_end = datetime.now()
            task_exec_time = time.monotonic() - t_start
            
            # Print Sukses
            print(f"[{vm.name}] ✅ SUKSES {task.name} | Waktu: {task_exec_time:.4f}s")
            
    except Exception as e:
        print(f"[{vm.name}] ❌ GAGAL {task.name}: {str(e)}")
        
    finally:
        # Catat data walaupun gagal, biar tetap terhitung
        if task_start is None: task_start = datetime.now()
        
        results_list.append({
            "index": task.id,
            "task_name": task.name,
            "vm_assigned": vm.name,
            "start_time": task_start,
            "exec_time": task_exec_time,
            "finish_time": task_end if task_end else datetime.now(),
            "wait_time": task_wait_time
        })

def write_results_to_csv(results_list: list, filename: str):
    if not results_list: return
    results_list.sort(key=lambda x: x['index'])
    
    headers = ["index", "task_name", "vm_assigned", "start_time", "exec_time", "finish_time", "wait_time"]
    
    formatted_rows = []
    if results_list:
        valid_starts = [r['start_time'] for r in results_list if r['start_time']]
        min_start = min(valid_starts) if valid_starts else datetime.now()
        
        for r in results_list:
            row = r.copy()
            # Ubah waktu tanggal jadi detik relatif (detik ke-0, detik ke-1, dst)
            if row['start_time']:
                row['start_time'] = (row['start_time'] - min_start).total_seconds()
            if row['finish_time']:
                row['finish_time'] = (row['finish_time'] - min_start).total_seconds()
            formatted_rows.append(row)

    try:
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(formatted_rows)
        print(f"\n📂 File CSV disimpan: {filename}")
    except Exception as e: print(f"Gagal simpan CSV: {e}")

def calculate_metrics(results_list: list, vms: list, total_time: float):
    try:
        df = pd.DataFrame(results_list)
        df['start_time'] = pd.to_datetime(df['start_time'])
        df['finish_time'] = pd.to_datetime(df['finish_time'])
        # Hanya hitung yang sukses (exec_time > 0)
        success_df = df[df['exec_time'] > 0].copy()
    except Exception: return

    if success_df.empty:
        print("\n⚠️ PERINGATAN: Tidak ada tugas yang berhasil diselesaikan.")
        return

    num_tasks = len(success_df)
    total_cpu_time = success_df['exec_time'].sum()
    total_wait_time = success_df['wait_time'].sum()
    avg_exec_time = success_df['exec_time'].mean()
    
    min_start = success_df['start_time'].min()
    success_df['rel_start'] = (success_df['start_time'] - min_start).dt.total_seconds()
    success_df['rel_finish'] = (success_df['finish_time'] - min_start).dt.total_seconds()
    
    avg_start_rel = success_df['rel_start'].mean()
    avg_finish_rel = success_df['rel_finish'].mean()

    # Makespan = Waktu dinding (Wall clock time)
    makespan = total_time
    throughput = num_tasks / makespan if makespan > 0 else 0
    
    # Utilitas Sumber Daya
    total_cores = sum(vm.cpu_cores for vm in vms)
    available_cpu_seconds = makespan * total_cores
    utilization = total_cpu_time / available_cpu_seconds if available_cpu_seconds > 0 else 0

    # Ketimpangan Beban (Imbalance Degree)
    vm_loads = success_df.groupby('vm_assigned')['exec_time'].sum()
    imbalance = 0
    if not vm_loads.empty:
        imbalance = (vm_loads.max() - vm_loads.min()) / vm_loads.mean()

    # OUTPUT DATA LENGKAP UNTUK LAPORAN
    print("\n" + "="*40)
    print(f"HASIL ANALISIS ALGORITMA FCFS")
    print(f"   Dataset: {DATASET_USED}")
    print("="*40)
    print(f"Total Tugas Selesai       : {num_tasks}")
    print(f"Makespan (Waktu Total)    : {makespan:.4f} detik")
    print(f"Throughput                : {throughput:.4f} tugas/detik")
    print(f"Total CPU Time            : {total_cpu_time:.4f} detik")
    print(f"Total Wait Time           : {total_wait_time:.4f} detik")
    print("-" * 40)
    print(f"Avg Start Time (Relative) : {avg_start_rel:.4f} detik")
    print(f"Avg Execution Time        : {avg_exec_time:.4f} detik")
    print(f"Avg Finish Time (Relative): {avg_finish_rel:.4f} detik")
    print("-" * 40)
    print(f"Imbalance Degree          : {imbalance:.4f}")
    print(f"Resource Utilization      : {utilization:.4%}")
    print("="*40)

# --- PROGRAM UTAMA ---

async def main():
    global DATASET_USED
    
    # target_dataset = 'dataset_random_stratified.txt' 
    # target_dataset = 'dataset_low_high.txt'
    # target_dataset = 'dataset_random.txt'
    
    DATASET_USED = target_dataset
    print(f"\n🚀 Memulai FCFS Scheduler...")
    print(f"📄 Membaca dataset: {target_dataset}")

    vms = [VM(name, spec['ip'], spec['cpu'], spec['ram_gb']) for name, spec in VM_SPECS.items()]
    tasks = load_tasks(target_dataset)
    if not tasks: return

    # JALANKAN OTAK FCFS
    assignment = fcfs_schedule(tasks, vms)
    
    # PERSIAPAN EKSEKUSI
    results = []
    # Membatasi jumlah koneksi per VM sesuai jumlah core agar adil
    semaphores = {vm.name: asyncio.Semaphore(vm.cpu_cores) for vm in vms} 
    
    print(f"\n📡 Mengirim tugas ke Server via IP Environment Variable...")
    
    async with httpx.AsyncClient() as client:
        coroutines = []
        
        # Susun daftar tugas
        tasks_map = {t.id: t for t in tasks}
        vms_map = {v.name: v for v in vms}
        
        for t_id, v_name in assignment.items():
            t = tasks_map[t_id]
            v = vms_map[v_name]
            sem = semaphores[v_name]
            coroutines.append(execute_task_on_vm(t, v, client, sem, results))
            
        # Eksekusi Paralel (Asinkron)
        start_t = time.monotonic()
        await asyncio.gather(*coroutines)
        duration = time.monotonic() - start_t
        
    # SIMPAN HASIL
    output_filename = f"result_fcfs_{target_dataset.replace('.txt', '.csv')}"
    write_results_to_csv(results, output_filename)
    calculate_metrics(results, vms, duration)

if __name__ == "__main__":
    asyncio.run(main())