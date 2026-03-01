import json
import os

def print_hierarchy(data, indent=0):
    """Fungsi rekursif untuk membedah struktur JSON beserta sampel valuenya."""
    spacing = "  " * indent
    
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                # Jika value kompleks (dict/list), cetak key dan tipe saja, lalu telusuri
                print(f"{spacing}├── {key} : <{type(value).__name__}>")
                print_hierarchy(value, indent + 1)
            else:
                # Jika value primitif, siapkan string valuenya
                val_str = str(value).replace('\n', ' ').replace('\r', '') # Hindari enter merusak tampilan
                
                # Potong max 20 karakter
                if len(val_str) > 20:
                    val_str = val_str[:20] + "..."
                
                # Tambahkan tanda kutip jika valuenya string agar lebih jelas
                if isinstance(value, str):
                    display_val = f'"{val_str}"'
                else:
                    display_val = val_str
                    
                # Cetak key, tipe, dan contoh valuenya
                print(f"{spacing}├── {key} : <{type(value).__name__}> = {display_val}")
                
    elif isinstance(data, list):
        print(f"{spacing}└── [List containing {len(data)} items]")
        if len(data) > 0:
            print(f"{spacing}    Sample item structure (Index 0):")
            # Telusuri item pertama saja sebagai representasi isi list
            print_hierarchy(data[0], indent + 2)
    else:
        # Jika data di dalam list adalah primitif (misal: ["teks 1", "teks 2"])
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