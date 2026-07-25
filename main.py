import sys
import argparse
import subprocess
import zipfile
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
import util

def get_bl_cp(model, region, version):
    print(f"Downloading firmware for {model}...")
    samloader_bin = str(Path(__file__).parent / "lib" / "samloader")
    subprocess.run([samloader_bin, "download", "-m", model, "-r", region, "-v", version, "-d", "/tmp"], check=True)
    
    firmware_zip = None
    for file in Path("/tmp").glob(f"{model}_*.zip"):
        firmware_zip = file
        break
        
    if not firmware_zip:
        raise FileNotFoundError(f"Zip for {model} not found in /tmp")
        
    out_blcp = Path(f"/tmp/blcp_{model}")
    out_blcp.mkdir(exist_ok=True)
    
    print(f"Extracting BL and CP for {model}...")
    with zipfile.ZipFile(firmware_zip, 'r') as z:
        for info in z.infolist():
            if info.filename.startswith("BL_") or info.filename.startswith("CP_"):
                print(f"  Extracting {info.filename}...")
                z.extract(info, out_blcp)
                
    firmware_zip.unlink()
    print(f"Success! BL/CP extracted to {out_blcp}")

def extract_tee(model, region, version):
    print(f"Downloading firmware with samloader-rs...")
    fm_zip = util.download_fm(version=version, variant=model, region=region, out_dir="/tmp")
    print(f"Downloaded firmware to: {fm_zip}")
    
    print("Extracting AP tarball from zip...")
    ap_path = None
    with zipfile.ZipFile(fm_zip, 'r') as z:
        for info in z.infolist():
            if info.filename.startswith("AP_"):
                z.extract(info, "/tmp")
                ap_path = Path("/tmp") / info.filename
                break
                
    if not ap_path:
        raise FileNotFoundError("Failed to find AP_ tarball in firmware zip")
    
    out_dir = Path(f"/tmp/vendor_extract_{model}")
    util.get_vendor(str(ap_path), str(out_dir), work_dir="/tmp")
    
    print(f"Testing TEE extraction for {model}...")
    tee_out_dir = Path(f"/tmp/tee_extract_{model}")
    util.get_tee(str(out_dir), str(tee_out_dir))
    
    print(f"Testing TEE zipping for {model}...")
    tee_zip_path = Path(f"/tmp/tee_{model}_{region}.zip")
    util.zip_tee(str(tee_out_dir), str(tee_zip_path))
    
    print("Cleaning up AP tarball and extracted vendor...")
    Path(ap_path).unlink(missing_ok=True)
    shutil.rmtree(out_dir, ignore_errors=True)
    shutil.rmtree(tee_out_dir, ignore_errors=True)
    
    print(f"Success for {model}! TEE zip: {tee_zip_path}")

def extract_sku(model, region, version):
    print(f"Downloading firmware with samloader-rs...")
    fm_zip = util.download_fm(version=version, variant=model, region=region, out_dir="/tmp")
    print(f"Downloaded firmware to: {fm_zip}")
    
    out_dir = Path(f"/tmp/sku_props")
    util.extract_sku_props(fm_zip_path=fm_zip, out_dir=str(out_dir), work_dir="/tmp", variant=model)
    
    print(f"Success! SKU props saved to {out_dir}/{model}.prop")

def main():
    parser = argparse.ArgumentParser(description="Samsung Firmware Extractor")
    parser.add_argument('--mode', choices=['tee', 'blcp', 'sku'], default='tee', help="Mode to run: 'tee' for TEE blobs, 'blcp' for Bootloader and Modem, 'sku' for SKU properties")
    args = parser.parse_args()

    variants = [
        {"model": "SM-A336E", "region": "XXV", "version": "A336EDXSEFYH2/A336EOLMEFYH2/A336EDXSEFYH2/A336EDXSEFYH2"},
        {"model": "SM-A336B", "region": "BTB", "version": "A336BXXSEFYH2/A336BOXMEFYH2/A336BXXSEFYH2/A336BXXSEFYH2"},
        {"model": "SM-A336M", "region": "ZTA", "version": "A336MUBSEFYH2/A336MOWOEFYH2/A336MUBSEFYH2/A336MUBSEFYH2"},
        {"model": "SM-A3360", "region": "TGY", "version": "A3360ZHSEFYH2/A3360TGYEFYH2/A3360ZHSEFYH2/A3360ZHSEFYH2"},
        {"model": "SM-A336N", "region": "KTC", "version": "A336NKSSBFYH1/A336NOKRBFYH1/A336NKOSBFYH1/A336NKSSBFYH1"},
    ]
    
    for v in variants:
        model = v["model"]
        region = v["region"]
        version = v["version"]
        print(f"\n{'='*50}\nProcessing {model} ({region}) in {args.mode.upper()} mode\n{'='*50}")
        
        try:
            if args.mode == 'tee':
                extract_tee(model, region, version)
            elif args.mode == 'blcp':
                get_bl_cp(model, region, version)
            elif args.mode == 'sku':
                extract_sku(model, region, version)
        except Exception as e:
            print(f"Failed to process {model}: {e}")

if __name__ == "__main__":
    main()
