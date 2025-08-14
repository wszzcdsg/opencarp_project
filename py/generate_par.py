import subprocess, os, shutil
from pathlib import Path

IMAGE = "docker.opencarp.org/opencarp/opencarp:latest"
MESH_IN_NAME = "Mesh_10954794.vtk"   # 你的原始 VTK
MESH_BASENAME = "atrium_mesh"        # 转换后基名（不带扩展名）

def ensure_dirs(base):
    for d in ["meshes", "par", "runs", "post"]:
        (base / d).mkdir(exist_ok=True)

def docker_run(cmd_list, base_dir: Path):
    full = ["docker","run","--rm","-t",
            "-v", f"{base_dir}:/work",
            IMAGE, "bash","-lc", " ".join(cmd_list)]
    print(">>", " ".join(full))
    subprocess.run(full, check=True)

def convert_mesh_if_needed(base_dir: Path):
    meshes = base_dir / "meshes"
    vtk_src = base_dir / "meshes" / MESH_IN_NAME
    if not vtk_src.exists():
        # 兼容用户把 VTK 放在根目录的情况
        root_vtk = base_dir / MESH_IN_NAME
        if root_vtk.exists():
            shutil.move(str(root_vtk), str(vtk_src))
        else:
            raise FileNotFoundError(f"找不到 {vtk_src}；请把 {MESH_IN_NAME} 放到项目根或 meshes/ 下")
    pts = meshes / f"{MESH_BASENAME}.pts"
    if pts.exists():
        print(f"[OK] 已有 {pts.name}，跳过转换")
        return
    print("[*] 运行 meshtool convert 把 VTK → openCARP 网格 ...")
    docker_run([
        f"meshtool convert -imsh=/work/meshes/{MESH_IN_NAME} -omsh=/work/meshes/{MESH_BASENAME}"
    ], base_dir)
    assert pts.exists(), "网格转换后未找到 .pts，请检查 meshtool 输出"

def pick_two_points(pts_path: Path):
    with pts_path.open() as f:
        n = int(f.readline().strip())
        # 取第2、4行（索引更分散可自定义）
        p1 = tuple(map(float, f.readline().split()))
        _ = f.readline()
        p2 = tuple(map(float, f.readline().split()))
    return p1, p2

def write_par(par_path: Path, mesh_basename: str, p1, p2, dx=300):
    # 生成 openCARP 参数（Courtemanche + 双刺激盒）
    with par_path.open("w", newline="\n") as f:
        f.write("simID=atrium_courtemanche_run\n")
        f.write(f"meshname=/work/meshes/{mesh_basename}\n")
        f.write("num_imp_regions=1\n")
        f.write("imp_region[0].im=Courtemanche\n")
        f.write("imp_region[0].num_IDs=1\n")
        f.write("imp_region[0].ID[0]=0\n")
        f.write("dt=10\n")          # µs
        f.write("tend=200.0\n")     # ms
        f.write("spacedt=1.0\n")
        f.write("gridout_i=2\n")
        f.write("num_stim=2\n")
        # stim 0
        f.write("stim[0].crct.type=0\n")
        f.write("stim[0].pulse.strength=120.0\n")
        f.write("stim[0].ptcl.start=1.0\n")
        f.write("stim[0].ptcl.duration=2.0\n")
        f.write(f"stim[0].elec.p0[0]={p1[0]-dx}\n")
        f.write(f"stim[0].elec.p0[1]={p1[1]-dx}\n")
        f.write(f"stim[0].elec.p0[2]={p1[2]-dx}\n")
        f.write(f"stim[0].elec.p1[0]={p1[0]+dx}\n")
        f.write(f"stim[0].elec.p1[1]={p1[1]+dx}\n")
        f.write(f"stim[0].elec.p1[2]={p1[2]+dx}\n")
        # stim 1
        f.write("stim[1].crct.type=0\n")
        f.write("stim[1].pulse.strength=120.0\n")
        f.write("stim[1].ptcl.start=20.0\n")
        f.write("stim[1].ptcl.duration=2.0\n")
        f.write(f"stim[1].elec.p0[0]={p2[0]-dx}\n")
        f.write(f"stim[1].elec.p0[1]={p2[1]-dx}\n")
        f.write(f"stim[1].elec.p0[2]={p2[2]-dx}\n")
        f.write(f"stim[1].elec.p1[0]={p2[0]+dx}\n")
        f.write(f"stim[1].elec.p1[1]={p2[1]+dx}\n")
        f.write(f"stim[1].elec.p1[2]={p2[2]+dx}\n")
    print(f"[OK] 生成参数：{par_path}")

def main():
    base = Path(__file__).resolve().parents[1]
    ensure_dirs(base)
    convert_mesh_if_needed(base)
    pts = base / "meshes" / f"{MESH_BASENAME}.pts"
    p1, p2 = pick_two_points(pts)
    par_path = base / "par" / "simulation.par"
    write_par(par_path, MESH_BASENAME, p1, p2)

if __name__ == "__main__":
    main()
