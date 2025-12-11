import os
import csv
import pyodbc
import pandas as pd
import datetime
import subprocess
import shutil

# --- CONFIGURE PATHS ---
PROCESSING_DIR = r"T:\Public\Projects\2469-JEA_WW\Processing"
GIS_FILE = r"T:\Public\Projects\2469-JEA_WW\2469_GIS.xlsx"
CSV_OUTPUT_FOLDER = r"T:\Public\Projects\2469-JEA_WW\Processing\CSVs"

# --- FFmpeg setup for checking video playback ---
def find_ffmpeg():
    exe_dir = os.path.dirname(os.path.abspath(__file__))
    ffmpeg_in_subfolder = os.path.join(exe_dir, "ffmpeg", "ffmpeg.exe")
    if os.path.isfile(ffmpeg_in_subfolder):
        return ffmpeg_in_subfolder
    ffmpeg_local = os.path.join(exe_dir, "ffmpeg.exe")
    if os.path.isfile(ffmpeg_local):
        return ffmpeg_local
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    return None

FFMPEG_PATH = find_ffmpeg()

def check_video_playable(video_path):
    if not FFMPEG_PATH:
        return "FFmpeg not found"
    cmd = [FFMPEG_PATH, "-v", "error", "-i", video_path, "-f", "null", "-"]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.stderr:
        return result.stderr.decode(errors="ignore").strip()
    return "OK"

# --- Utility: Find latest folder ---
def get_latest_folder(root_dir):
    subfolders = [os.path.join(root_dir, f) for f in os.listdir(root_dir) 
                  if os.path.isdir(os.path.join(root_dir, f)) and f != "CSVs"]
    if not subfolders:
        return None
    latest_folder = max(subfolders, key=os.path.getmtime)
    return latest_folder

# --- Pipe ID check ---
def check_pipe_ids(mdb_path, gis_file):
    print("Checking pipe IDs against GIS data...")
    # Connect to MDB
    conn_str = r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=" + mdb_path
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    cursor.execute("SELECT Pipe_Segment_Reference FROM PACP_Inspections")
    db_pipe_ids = set([str(r[0]).strip() for r in cursor.fetchall()])
    conn.close()

    # Read GIS pipe IDs
    gis_df = pd.read_excel(gis_file, usecols="C")
    gis_pipe_ids = set(gis_df.iloc[:, 0].dropna().astype(str).str.strip())

    mismatches = db_pipe_ids - gis_pipe_ids
    return db_pipe_ids, gis_pipe_ids, mismatches

# --- Media check ---
def verify_media(video_root, db_path):
    print("Verifying media files...")
    conn_str = r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=" + db_path
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    
    # Videos
    cursor.execute("SELECT Video_Name FROM PACP_Media_Inspections")
    expected_videos = set([str(r[0]).strip() for r in cursor.fetchall()])

    # Images
    cursor.execute("SELECT Image_Reference FROM PACP_Media_Conditions")
    expected_images = set([str(r[0]).strip() for r in cursor.fetchall()])
    conn.close()

    # Scan actual files in video folder and subfolders
    actual_videos = set()
    actual_images = set()
    for dirpath, _, filenames in os.walk(video_root):
        for f in filenames:
            if f.lower().endswith(".mp4"):
                actual_videos.add(f)
            elif f.lower().endswith(".jpg"):
                actual_images.add(f)

    missing_videos = expected_videos - actual_videos
    missing_images = expected_images - actual_images

    # Check MP4 playback
    video_status = {}
    for dirpath, _, filenames in os.walk(video_root):
        for f in filenames:
            if f.lower().endswith(".mp4"):
                file_path = os.path.join(dirpath, f)
                video_status[f] = check_video_playable(file_path)

    return {
        "expected_videos": len(expected_videos),
        "actual_videos": len(actual_videos),
        "missing_videos": missing_videos,
        "expected_images": len(expected_images),
        "actual_images": len(actual_images),
        "missing_images": missing_images,
        "video_status": video_status
    }

# --- Write CSV report ---
def write_report(pipe_mismatches, media_info, db_pipe_count, gis_pipe_count):
    date_str = datetime.datetime.now().strftime("%Y-%m-%d")
    os.makedirs(CSV_OUTPUT_FOLDER, exist_ok=True)
    csv_path = os.path.join(CSV_OUTPUT_FOLDER, f"{date_str}_Data_Check.csv")

    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Task", "Expected", "Actual", "Notes"])
        # Pipe IDs
        writer.writerow([
            "Pipe ID Check",
            db_pipe_count,
            gis_pipe_count,
            "; ".join(pipe_mismatches) if pipe_mismatches else "All matched"
        ])
        # Videos
        writer.writerow([
            "Videos",
            media_info["expected_videos"],
            media_info["actual_videos"],
            "; ".join(media_info["missing_videos"]) if media_info["missing_videos"] else "All present"
        ])
        # Images
        writer.writerow([
            "Images",
            media_info["expected_images"],
            media_info["actual_images"],
            "; ".join(media_info["missing_images"]) if media_info["missing_images"] else "All present"
        ])
        # Video playback status
        writer.writerow([])
        writer.writerow(["Video Playback Check", "", "", "Status per file"])
        for vid, status in media_info["video_status"].items():
            writer.writerow([vid, "", "", status])

    print(f"Validation complete! CSV saved to {csv_path}")

# --- Main ---
def main():
    print("Starting validation script...")
    latest_folder = get_latest_folder(PROCESSING_DIR)
    if not latest_folder:
        print("No folders found in processing directory.")
        return
    print(f"Latest folder detected: {latest_folder}")

    # Locate MDB
    mdb_path = os.path.join(latest_folder, "StandardPacpExchange.mdb")
    video_root = os.path.join(latest_folder, "Video")
    if not os.path.isfile(mdb_path):
        print("No MDB database found in latest folder. Exiting.")
        return
    if not os.path.isdir(video_root):
        print("No Video folder found in latest folder. Exiting.")
        return

    db_pipe_ids, gis_pipe_ids, mismatched_pipes = check_pipe_ids(mdb_path, GIS_FILE)
    media_info = verify_media(video_root, mdb_path)
    write_report(mismatched_pipes, media_info, len(db_pipe_ids), len(gis_pipe_ids))

if __name__ == "__main__":
    main()
