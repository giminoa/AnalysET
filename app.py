import streamlit as st
import pandas as pd
import numpy as np

# Veri Yolunu Tanımlama (Geçmiş oranları içeren dosya)
DATA_PATH = 'gecmis_oranlar_kapsamli.csv'
# NOT: Bu dosyanın yukarıda tanımlanan tüm oran sütunlarını içermesi gerekir.

# Veriyi önbelleğe alarak hızlı yükleme
@st.cache_data
def load_data(file_path):
    """CSV dosyasını yükler ve gerekli temizliği yapar."""
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        st.error(f"Hata: Veri dosyası '{file_path}' bulunamadı.")
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Veri yüklenirken hata oluştu: {e}")
        return pd.DataFrame()

    # Sütunları doğrula
    required_columns = ['Match_ID', 'Date', 'HT', 'AT', 'Final_Score', 'MS1_A', 'MS0_A', 'MS2_A', 'MS1_G', 'MS0_G', 'MS2_G']
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        st.error(f"Hata: CSV dosyasında eksik sütunlar var: {', '.join(missing_columns)}")
        return pd.DataFrame()

    # Oran sütunlarını sayısal yap
    for col in df.columns:
        if col.endswith('_A') or col.endswith('_G'):
            df[col] = pd.to_numeric(df[col], errors='coerce')

    # Temel NaN değerlerini temizle
    df.dropna(subset=['Final_Score'] + required_columns[5:], inplace=True)

    return df

# Uygulama Başlangıcı
def run_app():
    st.title("📊 Kapsamlı Oran Analizi MVP")
    st.subheader("Tüm Açılış ve Kapanış Oranlarına Dayalı Geçmiş Maç Sorgulama")

    df_tum_maclar = load_data(DATA_PATH)

    if df_tum_maclar.empty:
        st.stop()

    # --- Filtreleme Arayüzü (Sidebar) ---
    st.sidebar.header("Filtreleme Kalıpları")

    # Tüm oran sütunlarını dinamik olarak çekme (Sadece 'A' ve 'G' ile bitenleri kullanmak idealdir)
    available_odds = [col for col in df_tum_maclar.columns if col.endswith('_A') or col.endswith('_G')]

    # 1. Oran Tipi Seçimi (Örn: MS1 Açılış mı, 2.5 Alt Kapanış mı?)
    selected_odd_column = st.sidebar.selectbox(
        'Filtre Uygulanacak Oran Tipi',
        available_odds,
        index=available_odds.index('MS1_A') if 'MS1_A' in available_odds else 0
    )

    # 2. Oran Aralığı Seçimi
    max_val = df_tum_maclar[selected_odd_column].max() if not df_tum_maclar.empty else 10.0
    min_val = df_tum_maclar[selected_odd_column].min() if not df_tum_maclar.empty else 1.0

    range_min = st.sidebar.number_input(f'{selected_odd_column} Min. Oran',
                                         min_value=min_val, max_value=max_val, value=1.50)
    range_max = st.sidebar.number_input(f'{selected_odd_column} Max. Oran',
                                         min_value=min_val, max_value=max_val, value=2.50)

    # 3. Oran Değişimi Kontrolü (Düşen Oran Analizi)
    # Sadece 'A' (Açılış) oranı seçildiyse, değişim kontrolü sunulabilir.
    if selected_odd_column.endswith('_A'):
        closing_col = selected_odd_column.replace('_A', '_G')
        if closing_col in df_tum_maclar.columns:
            drop_check = st.sidebar.checkbox(f'Oran Düşmüş mü? ({closing_col} < {selected_odd_column})', False)
        else:
            drop_check = False
            st.sidebar.info(f"{closing_col} sütunu oran değişimi kontrolü için bulunamadı.")
    else:
        drop_check = False

    # 4. İstenen Sonuç Tipi (Analiz Hedefi)
    target_result = st.sidebar.selectbox(
        'Analiz Edilecek Hedef Sonuç',
        ['MS1', 'MS0', 'MS2', '2.5 Üst', '2.5 Alt']
    )

    filter_button = st.sidebar.button("Filtreyi Uygula ve Analiz Et")

    # --- Filtre Uygulama ve Analiz ---
    if filter_button:
        # Başlangıç filtrelemesi: Oran aralığına göre
        filtered_df = df_tum_maclar[
            (df_tum_maclar[selected_odd_column] >= range_min) &
            (df_tum_maclar[selected_odd_column] <= range_max)
        ]

        # İkincil filtreleme: Oran düşüşü kontrolü (VE mantığı)
        if drop_check:
            filtered_df = filtered_df[filtered_df[closing_col] < filtered_df[selected_odd_column]]

        st.header(f"Kriterlere Uyan Maç Sayısı: {len(filtered_df)}")

        if len(filtered_df) == 0:
            st.warning("Bu filtre kriterlerine uyan geçmiş maç bulunamadı.")
            return

        # Analiz
        def parse_final_score(score):
            try:
                ht_score, at_score = map(int, score.split('-'))
                return ht_score, at_score
            except:
                return 0, 0

        success_count = 0
        for index, row in filtered_df.iterrows():
            ht_score, at_score = parse_final_score(row['Final_Score'])
            total_goals = ht_score + at_score

            if target_result == 'MS1' and ht_score > at_score:
                success_count += 1
            elif target_result == 'MS0' and ht_score == at_score:
                success_count += 1
            elif target_result == 'MS2' and ht_score < at_score:
                success_count += 1
            elif target_result == '2.5 Üst' and total_goals > 2.5:
                success_count += 1
            elif target_result == '2.5 Alt' and total_goals < 2.5:
                success_count += 1

        success_rate = (success_count / len(filtered_df)) * 100 if len(filtered_df) > 0 else 0

        st.metric(label=f"Bu Oran Kalıbında '{target_result}' Gerçekleşme Yüzdesi",
                  value=f"%{success_rate:.2f}")

        st.dataframe(filtered_df[['Date', 'HT', 'AT', 'Final_Score', selected_odd_column] + ([closing_col] if drop_check else [])].head(20))

# Uygulamayı Çalıştırma
if __name__ == "__main__":
    run_app()
