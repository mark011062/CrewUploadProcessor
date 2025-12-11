import os
import zipfile
import shutil
from pathlib import Path

# === Paths ===
UPLOAD_DIR = Path(r"T:\Public\Projects\2469-JEA_WW\CrewDataUploads")
PROCESS_DIR = Path(r"T:\Public\Projects\2469-JEA_WW\Processing")
ARCHIVE_DIR = UPLOAD_DIR / "archive"   # optional

def ensure_dirs():
    PROCESS_DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

def process_zip_files():
    print(f"Checking for zip files in: {UPLOAD_DIR}")

    for zip_path in UPLOAD_DIR.glob("*.zip"):

        print(f"Found zip: {zip_path.name}")

        # Unzip into PROCESSING folder
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(PROCESS_DIR)
            print(f"Extracted to: {PROCESS_DIR}")

            # Move the processed zip to archive
            new_zip_location = ARCHIVE_DIR / zip_path.name
            shutil.move(str(zip_path), str(new_zip_location))
            print(f"Moved zip to archive: {new_zip_location}")

        except Exception as e:
            print(f"Error processing {zip_path.name}: {e}")

if __name__ == "__main__":
    ensure_dirs()
    process_zip_files()
