import os
import sys
import subprocess
import tarfile
import zipfile
import shutil
from pathlib import Path

if os.geteuid() != 0:
    print("This script must be run as root (e.g. with sudo)")
    sys.exit(1)

def run_cmd(cmd: list[str], check: bool = True):
    print(f"Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=check)

def download_fm(version: str, variant: str, region: str, out_dir: str) -> str:
    out_path = Path(out_dir)
    print(f"Downloading firmware for variant {variant}, version {version}, region {region}...")
    
    existing_zips = list(out_path.glob(f"{variant}_*.zip"))
    if existing_zips:
        print(f"Found existing firmware zip {existing_zips[0]}, skipping download.")
        return str(existing_zips[0])
    
    samloader_bin = str(Path(__file__).parent / "samloader")
    download_cmd = [samloader_bin, "download", "-m", variant, "-r", region, "-v", version, "-d", str(out_path)]
    print(f"Running: {' '.join(download_cmd)}")
    subprocess.run(download_cmd, check=True)
    
    for file in out_path.glob(f"{variant}_*.zip"):
        return str(file)
        
    raise FileNotFoundError("Failed to find downloaded zip file")

def get_vendor(ap_path: str, out_dir: str, work_dir: str):
    ap_path = Path(ap_path)
    out_path = Path(out_dir)
    work_path = Path(work_dir)

    print("Extracting super.img.lz4 from AP tarball...")
    super_lz4_path = work_path / "super.img.lz4"
    run_cmd(["tar", "-xf", str(ap_path), "-C", str(work_path), "super.img.lz4"])

    ap_path.unlink()
    
    if not super_lz4_path.exists():
        raise FileNotFoundError(f"super.img.lz4 not found in {ap_path}")

    print("Decompressing super.img.lz4 to super.img...")
    super_path = work_path / "super.img"
    run_cmd(["lz4", "-d", str(super_lz4_path), str(super_path)])
    
    super_lz4_path.unlink()

    print("Converting sparse super.img to raw...")
    super_raw_path = work_path / "super.raw.img"
    run_cmd(["simg2img", str(super_path), str(super_raw_path)])

    super_path.unlink()

    print("Unpacking super.raw.img using lpunpack...")
    lpunpack_script = Path(__file__).parent / "lpunpack.py"
    run_cmd(["python3", str(lpunpack_script), str(super_raw_path), str(work_path)])
    
    super_raw_path.unlink()
    
    vendor_img_path = work_path / "vendor.img"
    for file in work_path.glob("*.img"):
        if file.name != "vendor.img":
            file.unlink()

    if not vendor_img_path.exists():
        raise FileNotFoundError(f"vendor.img was not extracted!")

    vendor_m_path = work_path / "vendor_m"
    vendor_m_path.mkdir(exist_ok=True)

    print("Mounting vendor.img...")
    run_cmd(["mount", "-o", "ro", str(vendor_img_path), str(vendor_m_path)])

    try:
        print(f"Extracting vendor content to {out_path}...")
        out_path.mkdir(parents=True, exist_ok=True)
        run_cmd(["cp", "-a", f"{vendor_m_path}/.", str(out_path)])
    finally:
        print("Unmounting vendor_m...")
        run_cmd(["umount", str(vendor_m_path)])

        print("Cleaning up vendor.img and mount point...")
        vendor_m_path.rmdir()
        vendor_img_path.unlink()

    print("Vendor extraction complete!")

def get_tee(vendor_path: str, out_dir: str):
    vendor_path = Path(vendor_path)
    out_path = Path(out_dir)
    
    print(f"Extracting TEE blobs from {vendor_path} to {out_path}...")
    if out_path.exists():
        shutil.rmtree(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    
    found_tee = False
    
    teegris_dir = vendor_path / "tee"
    if teegris_dir.exists():
        shutil.copytree(teegris_dir, out_path / "tee")
        found_tee = True
        
    if not found_tee:
        raise FileNotFoundError(f"No TEE directories found in {vendor_path}")

    shutil.rmtree(vendor_path, ignore_errors=True)
        
    print("TEE extraction complete!")

def zip_tee(tee_path: str, out_dir: str):
    tee_path = Path(tee_path)
    out_path = Path(out_dir)
    
    if not tee_path.exists():
        raise FileNotFoundError(f"TEE path {tee_path} does not exist")
        
    print(f"Zipping TEE blobs from {tee_path} to {out_path}...")
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for file in tee_path.rglob("*"):
            if file.is_file():
                zf.write(file, file.relative_to(tee_path))
                
    shutil.rmtree(tee_path, ignore_errors=True)
    
    print("TEE zipping complete!")

def extract_sku_props(fm_zip_path: str, out_dir: str, work_dir: str, variant: str):
    fm_zip_path = Path(fm_zip_path)
    out_path = Path(out_dir)
    work_path = Path(work_dir)

    print("Extracting AP tarball from firmware zip...")
    ap_path = None
    with zipfile.ZipFile(fm_zip_path, 'r') as z:
        for info in z.infolist():
            if info.filename.startswith("AP_"):
                z.extract(info, work_path)
                ap_path = work_path / info.filename
                break

    if not ap_path:
        raise FileNotFoundError("Failed to find AP_ tarball in firmware zip")

    print("Extracting super.img.lz4 from AP tarball...")
    super_lz4_path = work_path / "super.img.lz4"
    run_cmd(["tar", "-xf", str(ap_path), "-C", str(work_path), "super.img.lz4"])

    ap_path.unlink()
    
    if not super_lz4_path.exists():
        raise FileNotFoundError(f"super.img.lz4 not found in {ap_path}")

    print("Decompressing super.img.lz4 to super.img...")
    super_path = work_path / "super.img"
    run_cmd(["lz4", "-d", str(super_lz4_path), str(super_path)])
    
    super_lz4_path.unlink()

    print("Converting sparse super.img to raw...")
    super_raw_path = work_path / "super.raw.img"
    run_cmd(["simg2img", str(super_path), str(super_raw_path)])

    super_path.unlink()

    print("Unpacking super.raw.img using lpunpack...")
    lpunpack_script = Path(__file__).parent / "lpunpack.py"
    run_cmd(["python3", str(lpunpack_script), str(super_raw_path), str(work_path)])
    
    super_raw_path.unlink()
    
    odm_img_path = work_path / "odm.img"
    for file in work_path.glob("*.img"):
        if file.name != "odm.img":
            file.unlink()

    if not odm_img_path.exists():
        raise FileNotFoundError(f"odm.img was not extracted!")

    odm_m_path = work_path / "odm_m"
    odm_m_path.mkdir(exist_ok=True)

    print("Mounting odm.img...")
    run_cmd(["mount", "-o", "ro", str(odm_img_path), str(odm_m_path)])

    try:
        print(f"Extracting SKU props...")
        build_prop_path = odm_m_path / "etc" / "build.prop"
        if not build_prop_path.exists():
            build_prop_path = odm_m_path / "build.prop"
            
        props_to_extract = [
            "ro.product.odm.model",
            "ro.product.odm.name",
            "ro.odm.build.fingerprint",
            "ro.odm.build.version.incremental"
        ]
        
        extracted_props = []
        if build_prop_path.exists():
            with open(build_prop_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    for prop in props_to_extract:
                        if line.startswith(f"{prop}="):
                            extracted_props.append(line)
        else:
            print("Warning: build.prop not found in odm.img!")

        out_path.mkdir(parents=True, exist_ok=True)
        out_prop_file = out_path / f"{variant}.prop"
        with open(out_prop_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(extracted_props) + '\n')
            
        print(f"Saved SKU props to {out_prop_file}")
    finally:
        print("Unmounting odm_m...")
        run_cmd(["umount", str(odm_m_path)])

        print("Cleaning up odm.img and mount point...")
        odm_m_path.rmdir()
        odm_img_path.unlink()

    print("SKU props extraction complete!")
