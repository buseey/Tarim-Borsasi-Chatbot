import pandas as pd
import os
import shutil

def normalize_and_save(file_path):
    try:
        df = pd.read_excel(file_path)
        print(f"'{file_path}' dosyası başarıyla okundu.")

        file_name = os.path.basename(file_path)
        base_name = os.path.splitext(file_name)[0]

        df_enstrumanlar = df[['Enstrüman Sınıfı', 'ISIN Kodu', 'İşlem Kodu']].drop_duplicates().reset_index(drop=True)
        df_enstrumanlar.insert(0, 'enstruman_id', range(1, 1 + len(df_enstrumanlar)))

        df_islem_verileri = pd.merge(df, df_enstrumanlar, on=['Enstrüman Sınıfı', 'ISIN Kodu', 'İşlem Kodu'],
                                     how='left')
        df_islem_verileri.drop(columns=['Enstrüman Sınıfı', 'ISIN Kodu'], inplace=True)

        output_dir = "normalized_data"
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        df_enstrumanlar.to_csv(os.path.join(output_dir, f"{base_name}_enstrumanlar.csv"), index=False)
        df_islem_verileri.to_csv(os.path.join(output_dir, f"{base_name}_islem_verileri.csv"), index=False)

        print(f"'{file_name}' dosyası için normalizasyon tamamlandı ve 'normalized_data' klasörüne kaydedildi.")

        return True

    except Exception as e:
        print(f"Hata: '{file_path}' dosyası işlenirken bir hata oluştu: {e}")
        return False

def process_all_files_in_directory(directory):

    if not os.path.isdir(directory):
        print(f"Hata: '{directory}' klasörü bulunamadı.")
        return

    processed_dir = os.path.join(directory, "processed")
    if not os.path.exists(processed_dir):
        os.makedirs(processed_dir)
        print(f"'{processed_dir}' klasörü oluşturuldu.")

    excel_files = [f for f in os.listdir(directory) if f.endswith(('.xlsx', '.xls', '.csv'))]

    if not excel_files:
        print(f"'{directory}' klasöründe işlenecek yeni Excel veya CSV dosyası bulunamadı.")
        return

    for file_name in excel_files:
        file_path = os.path.join(directory, file_name)

        is_successful = normalize_and_save(file_path)

        if is_successful:

            shutil.move(file_path, os.path.join(processed_dir, file_name))
            print(f"'{file_name}' dosyası '{processed_dir}' klasörüne taşındı.")

if __name__ == "__main__":
    data_folder = "monthly-data"
    process_all_files_in_directory(data_folder)