import os
import re
import requests
import pandas as pd
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

# === CONFIGURATION ===
API_KEY = "57DC2A313122FABA73A66C0C3237C89E4B41CE982C551AEAB0678F66C77B6880"
BASE_URL = "https://ad.grassfish.tv/gv2/webservices/API/v1.18"
LOG_FOLDER = os.path.join(os.getcwd(), "Desktop", "playout-report", "logs")

# === EXPORT OPTIONS ===
SPLIT_BY_DATE = False
SPLIT_BY_BOX = False
INCLUDE_FIRST_PLAY = True
INCLUDE_LAST_PLAY = True

# === PARSE MODE ===
MODE = "android"

# === BOXES CONFIG ===
BOXES = {
    "SL25-AT8010-001": ["2025-07-06", "2025-07-07"],
    "SL24-AT4020-003": ["2025-07-06", "2025-07-07"]
}

BOX_COLORS = [
    "D9EAD3", "CFE2F3", "FCE5CD", "EAD1DC", "FFF2CC", "D0E0E3", "F4CCCC", "E6B8AF",
    "FFD966", "D5A6BD", "A2C4C9", "B4A7D6", "C9DAF8", "B6D7A8", "A4C2F4", "F6B26B",
    "76A5AF", "FFE599", "DD7E6B", "B7B7B7", "A4A4A4", "C27BA0", "9FC5E8", "93C47D"
]

# === GET PLAYER INFO ===
def get_player_info_by_box(box_id):
    url = f"{BASE_URL}/Players/ByBoxId/{box_id}"
    headers = {"Accept": "application/json", "X-ApiKey": API_KEY}
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        try:
            data = response.json()
            player_id = data.get("Id")
            name = data.get("Name", "")
            if player_id:
                print(f"🔍 Box {box_id} → Player ID: {player_id}, Name: {name}")
                return player_id, name
        except Exception as e:
            print(f"⚠️ JSON parse error for {box_id}: {e}")
    print(f"❌ Failed to fetch Player ID for {box_id}: {response.status_code}")
    return None

# === DOWNLOAD LOG ===
def download_log(player_id, box_id, date_str):
    log_name = f"{date_str.replace('-', '')}_{box_id}.txt"
    url = f"{BASE_URL}/Players/{player_id}/Logs/Player/{date_str.replace('-', '')}.log"
    headers = {"Accept": "application/octet-stream", "X-ApiKey": API_KEY}
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        os.makedirs(LOG_FOLDER, exist_ok=True)
        with open(os.path.join(LOG_FOLDER, log_name), "wb") as f:
            f.write(response.content)
        print(f"✅ Downloaded: {log_name}")
    else:
        print(f"❌ Download failed for {log_name}: {response.status_code}")

# === PARSE LOG FOR SPOT COUNTS ONLY (je nach MODE) ===
def parse_log_counts(filepath, box_id, box_name, mode="android"):
    data = []
    with open(filepath, "r", encoding="utf-8") as file:
        for line in file:
            if mode == "android":
                # Android-Log: Suche nach PlaybackViewModel Play, z.B. "[PlaybackViewModel] Play ... [X] [SPOT_ID, a:1.0, v:1, PLAY]"
                match = re.search(r'\[PlaybackViewModel\] Play.*?\[X\] \[(\d+), a:[\d.]+, v:\d, PLAY\]', line)
                if match:
                    spot_id = match.group(1)
                    data.append((box_id, box_name, "", spot_id))  # Kein Datum, nur ID
            else:
                # Qt-Log: Zeilen wie "10.06.2024 ... Spot 'Spotname XY' played for ..."
                if "played for" in line:
                    match = re.search(r"(\d{2}\.\d{2}\.\d{4}) .*Spot '(.+?)' played for", line)
                    if match:
                        date_str = match.group(1)
                        spot_name = match.group(2).strip()
                        data.append((box_id, box_name, date_str, spot_name))
    if mode == "android":
        return pd.DataFrame(data, columns=["box_id", "box_name", "date", "spot_id"])
    else:
        return pd.DataFrame(data, columns=["box_id", "box_name", "date", "spot_name"])

# === DOWNLOAD LOGS ===
print("📅 Starting log downloads...")
box_names = {}

for box_id, dates in BOXES.items():
    result = get_player_info_by_box(box_id)
    if result:
        player_id, box_name = result
        box_names[box_id] = box_name
        for date in dates:
            download_log(player_id, box_id, date)

# === PARSE LOG FILES ===
print("\n🧹 Parsing logs and generating counts...")
all_data = pd.DataFrame()

for filename in os.listdir(LOG_FOLDER):
    if filename.endswith(".txt") and "_" in filename:
        try:
            _, box_id = filename.replace(".txt", "").split("_")
            filepath = os.path.join(LOG_FOLDER, filename)
            df = parse_log_counts(filepath, box_id, box_names.get(box_id, ""), MODE)
            all_data = pd.concat([all_data, df], ignore_index=True)
        except Exception as e:
            print(f"⚠️ Error in file {filename}: {e}")

# === AGGREGATE SPOT COUNTS ===
if not all_data.empty:
    if MODE == "android":
        # Gruppiere nach box_id, box_name, spot_id
        spot_stats = (
            all_data.groupby(["box_id", "box_name", "spot_id"])
            .size()
            .reset_index(name="played_count")
        )
        spot_stats["spot_name"] = spot_stats["spot_id"]  # Zeige ID als Name
        spot_stats["date"] = ""
        spot_stats = spot_stats[["box_id", "box_name", "spot_name", "played_count", "date"]]
    else:
        # Gruppiere wie gehabt nach box_id, box_name, spot_name, date
        spot_stats = (
            all_data.groupby(["box_id", "box_name", "date", "spot_name"])
            .size()
            .reset_index(name="played_count")
        )
        spot_stats = spot_stats[["box_id", "box_name", "spot_name", "played_count", "date"]]

    output_file = os.path.join(LOG_FOLDER, "spot_statistics_output.xlsx")

    # === EXCEL EXPORT ===
    wb = Workbook()
    wb.remove(wb.active)

    box_id_colors = {box: BOX_COLORS[i % len(BOX_COLORS)] for i, box in enumerate(spot_stats["box_id"].unique())}

    def write_sheet(ws, group_df):
        for col_idx, col_name in enumerate(group_df.columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.font = Font(bold=True)

        for row_idx, row in enumerate(group_df.itertuples(index=False), start=2):
            for col_idx, value in enumerate(row, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                if group_df.columns[col_idx - 1] == "box_id":
                    color = box_id_colors.get(value)
                    if color:
                        cell.fill = PatternFill(start_color=color, end_color=color, fill_type="solid")

        for col in ws.columns:
            max_len = max(len(str(cell.value)) if cell.value else 0 for cell in col)
            ws.column_dimensions[get_column_letter(col[0].column)].width = max_len + 2

    if SPLIT_BY_DATE and SPLIT_BY_BOX:
        for (date, box_id), group_df in spot_stats.groupby(["date", "box_id"]):
            sheet_name = f"{date}_{box_id}"[:31]
            ws = wb.create_sheet(title=sheet_name)
            write_sheet(ws, group_df.reset_index(drop=True))
    elif SPLIT_BY_DATE:
        for date, group_df in spot_stats.groupby("date"):
            ws = wb.create_sheet(title=str(date)[:31])
            write_sheet(ws, group_df.reset_index(drop=True))
    elif SPLIT_BY_BOX:
        for box_id, group_df in spot_stats.groupby("box_id"):
            ws = wb.create_sheet(title=box_id[:31])
            write_sheet(ws, group_df.reset_index(drop=True))
    else:
        ws = wb.create_sheet(title="All Data")
        write_sheet(ws, spot_stats.reset_index(drop=True))

    try:
        wb.save(output_file)
        print(f"\n✅ Spot statistics saved to '{output_file}'")
        os.startfile(output_file)
    except PermissionError:
        print(f"❌ Could not write to '{output_file}' — is it open in Excel?")
else:
    print("⚠️ No data to export.")
