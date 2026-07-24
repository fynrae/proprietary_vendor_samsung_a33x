import os
import subprocess
import tarfile
import zipfile
import shutil
from pathlib import Path

def run_cmd(cmd: list[str], check: bool = True):
    print(f"Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=check)

def download_ap(version: str, variant: str, region: str, out_dir: str) -> str:
    out_path = Path(out_dir)
    print(f"Downloading AP for variant {variant}, version {version}, region {region}...")
    
    existing_zips = list(out_path.glob(f"{variant}_*.zip"))
    if existing_zips:
        print(f"Found existing firmware zip {existing_zips[0]}, skipping download.")
    else:
        samloader_bin = str(Path(__file__).parent / "samloader")
        download_cmd = [samloader_bin, "download", "-m", variant, "-r", region, "-v", version, "-d", str(out_path)]
        print(f"Running: {' '.join(download_cmd)}")
        subprocess.run(download_cmd, check=True)
    
    print("Extracting AP tarball from zip...")
    ap_path = None
    firmware_zip = None
    for file in out_path.glob(f"{variant}_*.zip"):
        firmware_zip = file
        break
        
    if not firmware_zip:
        raise FileNotFoundError("Failed to find downloaded zip file")
        
    with zipfile.ZipFile(firmware_zip, 'r') as z:
        for info in z.infolist():
            if info.filename.startswith("AP_"):
                z.extract(info, out_path)
                ap_path = out_path / info.filename
                break
                
    firmware_zip.unlink()
    
    if not ap_path:
        raise FileNotFoundError("Failed to find AP_ tarball in decrypted zip")
        
    return str(ap_path)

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
    run_cmd(["sudo", "mount", "-o", "ro", str(vendor_img_path), str(vendor_m_path)])

    try:
        print(f"Extracting vendor content to {out_path}...")
        out_path.mkdir(parents=True, exist_ok=True)
        run_cmd(["sudo", "cp", "-a", f"{vendor_m_path}/.", str(out_path)])
    finally:
        print("Unmounting vendor_m...")
        run_cmd(["sudo", "umount", str(vendor_m_path)])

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