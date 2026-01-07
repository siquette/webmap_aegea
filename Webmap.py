import streamlit as st
import pandas as pd
import geopandas as gpd
import pydeck as pdk

st.set_page_config(layout="wide", page_title="Aegea - Gestão de Ativos")

# --- ENGENHARIA DE DADOS (CARGA E RIGOR TÉCNICO) ---
@st.cache_data
def load_and_fix_data(path: str):
    try:
        # Leitura e normalização dialética de colunas
        gdf = gpd.read_file(path)
        gdf.columns = [c.strip().upper() for c in gdf.columns]
        
        # Sincronização de Geometria (Mitigando erro de active geometry)
        geom_col = gdf.select_dtypes(include=['geometry']).columns[0]
        gdf = gdf.set_geometry(geom_col).to_crs("EPSG:4326")
        
        # Extração de Coordenadas (Garantindo precisão para o motor WebGL)
        gdf['LAT'] = pd.to_numeric(gdf.geometry.y, errors='coerce')
        gdf['LON'] = pd.to_numeric(gdf.geometry.x, errors='coerce')
        
        return gdf.dropna(subset=['LAT', 'LON'])
    except Exception as e:
        st.error(f"Erro na análise de território: {e}")
        return pd.DataFrame()

def get_color_logic(val):
    """Mapeamento de Semáforo Cartográfico: Valor -> Status e RGB"""
    if pd.isna(val): return "Sem Dados", [150, 150, 150, 150]
    if val < 2: return "Crítico", [215, 25, 28, 230]   # Vermelho
    if val < 3: return "Moderado", [253, 174, 97, 230]  # Laranja
    if val < 4: return "Bom", [171, 217, 233, 230]      # Azul Claro
    return "Excelente", [44, 123, 182, 230]             # Azul Escuro

# --- EXECUÇÃO DO FLUXO ---
PATH = '/home/ras/onedrive_ro/h2r/linux/geocodig/web_map/dados/mapa_atualizado.gpkg'
gdf = load_and_fix_data(PATH)

if not gdf.empty:
    # --- SIDEBAR: CONTROLES TERRITORIAIS ---
    st.sidebar.title("📍 Filtros Operacionais")
    
    # 1. Filtro de Unidade de Negócio (Diretoria) - Restaurado
    diretorias = sorted(gdf['DIRETORIA1'].dropna().unique())
    sel_dirs = st.sidebar.multiselect("Unidade de Negócio (Diretoria)", diretorias, default=diretorias)
    
    # 2. Seleção de Indicador (IFA, IQPA, IACOM)
    indicadores = [c for c in gdf.columns if any(x in c for x in ['IFA', 'IQPA', 'IACOM']) and 'MÉDIA' in c]
    sel_ind = st.sidebar.selectbox("Indicador Ativo", indicadores)
    
    # 3. Processamento de Cores e Status
    gdf[['STATUS', 'COLOR']] = gdf[sel_ind].apply(lambda x: pd.Series(get_color_logic(x)))
    
    # 4. Filtro de Status (Qualidade)
    status_opcoes = ["Crítico", "Moderado", "Bom", "Excelente"]
    sel_status = st.sidebar.multiselect("Filtrar Qualidade", status_opcoes, default=status_opcoes)
    
    # FILTRAGEM FINAL (Lógica de Conjuntos)
    # Removemos nulos do indicador selecionado para evitar 'pontos fantasmas'
    df_f = gdf[
        (gdf['DIRETORIA1'].isin(sel_dirs)) & 
        (gdf['STATUS'].isin(sel_status)) &
        (gdf[sel_ind].notnull())
    ].copy()


    

    # --- LEGENDA CARTOGRÁFICA ---
    st.sidebar.markdown("---")
    legend_html = f"""
    <div style="background-color: #ffffff; padding: 12px; border-radius: 8px; border: 1px solid #d1d1d1; color: #31333f;">
        <b style="font-size: 14px;">Legenda: {sel_ind}</b><br>
        <span style="color:#d7191c;">●</span> Crítico (1-2)<br>
        <span style="color:#fdae61;">●</span> Moderado (2-3)<br>
        <span style="color:#abd9e9;">●</span> Bom (3-4)<br>
        <span style="color:#2c7bb6;">●</span> Excelente (4-5)
    </div>
    """
    st.sidebar.markdown(legend_html, unsafe_allow_html=True)

    # --- RENDERIZAÇÃO DO MAPA PYDECK ---
    # Camada de pontos otimizada para visibilidade em basemaps claros
    layer = pdk.Layer(
        "ScatterplotLayer",
        df_f,
        get_position='[LON, LAT]',
        get_fill_color='COLOR',
        get_radius=180,
        pickable=True,
        opacity=0.9,
        stroked=True,
        filled=True,
        radius_min_pixels=4,
        radius_max_pixels=12,
        line_width_min_pixels=1,
        get_line_color=[255, 255, 255] # Borda branca para contraste
    )

    # Centralização dinâmica baseada na seleção territorial
    view_state = pdk.ViewState(
        latitude=df_f['LAT'].mean() if not df_f.empty else -15,
        longitude=df_f['LON'].mean() if not df_f.empty else -50,
        zoom=10,
        pitch=0
    )

    st.title(f"Monitoramento Territorial: {sel_ind}")
    
    if not df_f.empty:
        # Usamos o estilo 'light' nativo do deck.gl para evitar o mapa escuro
        st.pydeck_chart(
    pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        map_style=pdk.map_styles.LIGHT, 
        tooltip={
            "html": "<b>Unidade:</b> {DIRETORIA1}<br><b>Bairro:</b> {BAIRRO}<br><b>Nota:</b> {"+sel_ind+"}<br><b>Status:</b> {STATUS}",
            "style": {"backgroundColor": "#2c3e50", "color": "white"}
        }
    ),
    height=700  # 👈 aumenta a altura vertical do mapa
)

        st.caption(f"Analisando {len(df_f)} pontos ativos no território.")
    else:
        st.warning("⚠️ Seleção vazia. Ajuste as Diretorias ou o Status na barra lateral.")

else:
    st.error("Erro Crítico: Não foi possível ler o GeoPackage. Verifique o caminho e a integridade do arquivo.")