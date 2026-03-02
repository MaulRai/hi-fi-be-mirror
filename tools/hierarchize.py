# ruff: noqa: E501

import json
import os

def print_hierarchy(data, indent=0):
    """Fungsi rekursif untuk membedah struktur JSON beserta sampel valuenya."""
    spacing = "  " * indent
    
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                print(f"{spacing}├── {key} : <{type(value).__name__}>")
                print_hierarchy(value, indent + 1)
            else:
                val_str = str(value).replace('\n', ' ').replace('\r', '')
                
                if len(val_str) > 20:
                    val_str = val_str[:20] + "..."
                
                if isinstance(value, str):
                    display_val = f'"{val_str}"'
                else:
                    display_val = val_str
                    
                print(f"{spacing}├── {key} : <{type(value).__name__}> = {display_val}")
                
    elif isinstance(data, list):
        print(f"{spacing}└── [List containing {len(data)} items]")
        if len(data) > 0:
            print(f"{spacing}    Sample item structure (Index 0):")
            print_hierarchy(data[0], indent + 2)
    else:
        val_str = str(data).replace('\n', ' ').replace('\r', '')
        if len(val_str) > 20:
            val_str = val_str[:20] + "..."
            
        if isinstance(data, str):
            display_val = f'"{val_str}"'
        else:
            display_val = val_str
            
        print(f"{spacing}├── <{type(data).__name__}> = {display_val}")

def analyze_json_files(file_list):
    for file_name in file_list:
        print(f"\n{'='*50}")
        print(f"📁 Analyzing File: {file_name}")
        print(f"{'='*50}")
        
        if not os.path.exists(file_name):
            print(f"❌ Error: File '{file_name}' tidak ditemukan.")
            continue
            
        try:
            with open(file_name, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            print("Hierarki Struktur:")
            print_hierarchy(data)
            
        except json.JSONDecodeError:
            print(f"❌ Error: '{file_name}' bukan format JSON yang valid.")
        except Exception as e:
            print(f"❌ Terjadi kesalahan: {e}")

def main():
    json_dir = 'context'
    list_file_json = []
    
    for root, dirs, files in os.walk(json_dir):
        for file in files:
            if file.endswith('.json'):
                list_file_json.append(os.path.join(root, file))

    if not list_file_json:
        print(f"Tidak ada file .json ditemukan di dalam folder '{json_dir}'.")
    else:
        analyze_json_files(list_file_json)

if __name__ == "__main__":
    main()