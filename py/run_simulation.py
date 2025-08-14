import re, subprocess
from pathlib import Path
from datetime import datetime

IMAGE = "docker.opencarp.org/opencarp/opencarp:latest"
MESH_BASENAME = "atrium_mesh"

def docker_run(cmd_list, base_dir: Path):
    full = [
        "docker","run","--rm","-t",
        "-v", f"{base_dir}:/work",
        "-e", "OMP_NUM_THREADS=16",  # ← 关键：强制 16 线程
        IMAGE, "bash","-lc", " ".join(cmd_list)
    ]
    print(">>", " ".join(full))
    subprocess.run(full, check=True)

def replace_simid(src_par: Path, dst_par: Path, simid: str):
    text = src_par.read_text()
    if re.search(r"^simID\s*=", text, flags=re.M):
        text = re.sub(r"^simID\s*=.*$", f"simID={simid}", text, flags=re.M)
    else:
        text = f"simID={simid}\n" + text
    dst_par.write_text(text, newline="\n")

def main():
    base = Path(__file__).resolve().parents[1]
    (base/"runs").mkdir(exist_ok=True)
    (base/"post").mkdir(exist_ok=True)

    # 唯一 simID + par 副本
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    simid = f"atrium_{stamp}"
    src_par = base / "par" / "simulation.par"
    dst_par = base / "par" / f"simulation_{stamp}.par"
    replace_simid(src_par, dst_par, simid)
    print(f"[*] 本次 simID = {simid}")

    # 在 /work 下运行 openCARP
    docker_run([
        "cd /work && openCARP +F /work/par/" + dst_par.name
    ], base)

    # —— 宿主机上自动探测 vm.igb 落点 ——
    host_vm_in_runs = base / "runs" / simid / "vm.igb"
    host_vm_in_root = base / simid / "vm.igb"
    if host_vm_in_runs.exists():
        vm_host_path = host_vm_in_runs
        vm_cont_path = f"/work/runs/{simid}/vm.igb"
    elif host_vm_in_root.exists():
        vm_host_path = host_vm_in_root
        vm_cont_path = f"/work/{simid}/vm.igb"
    else:
        maybe_dirs = [p for p in [base/"runs"/simid, base/simid] if p.exists()]
        print("[!] 没找到 vm.igb，以下目录可供排查：", [str(p) for p in maybe_dirs])
        raise FileNotFoundError("未找到 vm.igb，请检查 openCARP 输出目录。")

    print(f"[OK] 找到输出：{vm_host_path}")

    # collect 为 Ensight .case
    out_prefix = f"post/result_{stamp}"
    docker_run([
        f"meshtool collect -imsh=/work/meshes/{MESH_BASENAME} "
        f"-omsh=/work/{out_prefix} "
        f"-nod={vm_cont_path}"
    ], base)

    case_path = base / f"{out_prefix}.case"
    print("\n[OK] 合并完成！请在 ParaView 打开：")
    print(case_path)

if __name__ == "__main__":
    main()
