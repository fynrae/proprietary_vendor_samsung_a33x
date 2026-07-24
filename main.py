import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
import util

def main():
    variants = [
        {"model": "SM-A336E", "region": "XXV", "version": "A336EDXSEFYH2/A336EOLMEFYH2/A336EDXSEFYH2/A336EDXSEFYH2"},
        {"model": "SM-A336B", "region": "BTB", "version": "A336BXXSEFYH2/A336BOXMEFYH2/A336BXXSEFYH2/A336BXXSEFYH2"},
        {"model": "SM-A336M", "region": "ZTA", "version": "A336MUBSEFYH2/A336MOWOEFYH2/A336MUBSEFYH2/A336MUBSEFYH2"},
        {"model": "SM-A3360", "region": "TGY", "version": "A3360ZHSEFYH2/A3360ZZHEFYH2/A3360ZHSEFYH2/A3360ZHSEFYH2"},
        {"model": "SM-A336N", "region": "KTC", "version": "A336NKSSBFYH1/A336NOKRBFYH1/A336NKSSBFYH1/A336NKSSBFYH1"},
    ]
    
    for v in variants:
        model = v["model"]
        region = v["region"]
        version = v["version"]
        print(f"\n{'='*50}\nProcessing {model} ({region})\n{'='*50}")
        
        try:
            print(f"Downloading AP with samloader-rs...")
            ap_path = util.download_ap(version=version, variant=model, region=region, out_dir="/tmp")
            print(f"Downloaded AP to: {ap_path}")
            
            out_dir = Path(f"/tmp/vendor_extract_{model}")
            util.get_vendor(ap_path, str(out_dir), work_dir="/tmp")
            
            print(f"Testing TEE extraction for {model}...")
            tee_out_dir = Path(f"/tmp/tee_extract_{model}")
            util.get_tee(str(out_dir), str(tee_out_dir))
            
            print(f"Testing TEE zipping for {model}...")
            tee_zip_path = Path(f"/tmp/tee_{model}_{region}.zip")
            util.zip_tee(str(tee_out_dir), str(tee_zip_path))
            
            print("Cleaning up AP tarball and extracted vendor...")
            Path(ap_path).unlink(missing_ok=True)
            import shutil
            shutil.rmtree(out_dir, ignore_errors=True)
            shutil.rmtree(tee_out_dir, ignore_errors=True)
            
            print(f"Success for {model}! TEE zip: {tee_zip_path}")
        except Exception as e:
            print(f"Failed to process {model}: {e}")

if __name__ == "__main__":
    main()
