import os
import zipfile
from pathlib import Path

zip_path = r"E:\NGUYEN VAN PHONG\Admin.zip"
target_base = r"C:\Users\Admin"

print("Opening Admin.zip...")
with zipfile.ZipFile(zip_path, 'r') as z:
    all_names = z.namelist()
    
    # 1. xiaozhi-nextjs (exclude node_modules)
    nextjs_prefix = "Desktop/Xiaozhi/xiaozhi-nextjs/"
    nextjs_files = [
        n for n in all_names 
        if n.startswith(nextjs_prefix) and "node_modules" not in n
    ]
    
    # 2. xiaozhi-local-chat (exclude venv if any)
    local_chat_prefix = "Desktop/Xiaozhi/xiaozhi-local-chat/"
    local_chat_files = [
        n for n in all_names 
        if n.startswith(local_chat_prefix) and "venv" not in n
    ]
    
    # 3. xiaozhi_auth.sqlite3
    other_files = [
        "Desktop/Xiaozhi/xiaozhi_auth.sqlite3"
    ]
    
    to_extract = nextjs_files + local_chat_files + [f for f in other_files if f in all_names]
    print(f"Total files to extract: {len(to_extract)}")
    
    for i, name in enumerate(to_extract):
        if i % 100 == 0:
            print(f"Extracting {i}/{len(to_extract)}: {name}")
        z.extract(name, target_base)

print("Extraction completed successfully!")
