import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="AndesRetail – Tablero comercial", page_icon="📈", layout="wide")

COLORES = {'Clientes VIP': '#2a9d8f',
           'Clientes en Riesgo': '#e76f51',
           'Clientes en Crecimiento': '#457b9d'}


# Cargar la base segmentada y los perfiles de los clústeres
@st.cache_data
def cargar_datos():
    clientes = pd.read_csv('clientes_segmentados.csv')
    perfiles = pd.read_csv('perfiles_clusters.csv')
    return clientes, perfiles


try:
    clientes, perfiles = cargar_datos()
except Exception as e:
    st.error(f"Error al cargar los archivos: {e}")
    st.stop()

st.title("📈 AndesRetail – Tablero comercial de segmentos")
st.write("Explora la cartera de clientes por segmento y filtra por país, categoría, canal, gasto y recencia.")

# 1. Panel lateral de filtros globales
st.sidebar.header("Filtros")

segmentos = st.sidebar.multiselect("Segmento", perfiles['Segmento'].tolist(),
                                   default=perfiles['Segmento'].tolist())
paises = st.sidebar.multiselect("País", sorted(clientes['Pais'].unique()),
                                default=sorted(clientes['Pais'].unique()))
categorias = st.sidebar.multiselect("Categoría favorita", sorted(clientes['Categoria_Favorita'].unique()),
                                    default=sorted(clientes['Categoria_Favorita'].unique()))
canales = st.sidebar.multiselect("Canal principal", sorted(clientes['Canal_Principal'].unique()),
                                 default=sorted(clientes['Canal_Principal'].unique()))

g_min, g_max = float(clientes['Gasto_Total_USD'].min()), float(clientes['Gasto_Total_USD'].max())
rango_gasto = st.sidebar.slider("Gasto total (USD)", min_value=g_min, max_value=g_max,
                                value=(g_min, g_max), step=10.0)

r_min, r_max = int(clientes['Recencia_Dias'].min()), int(clientes['Recencia_Dias'].max())
rango_recencia = st.sidebar.slider("Recencia (días)", min_value=r_min, max_value=r_max,
                                   value=(r_min, r_max), step=1)

# Aplicar los filtros
filtrado = clientes[
    clientes['Segmento'].isin(segmentos)
    & clientes['Pais'].isin(paises)
    & clientes['Categoria_Favorita'].isin(categorias)
    & clientes['Canal_Principal'].isin(canales)
    & clientes['Gasto_Total_USD'].between(*rango_gasto)
    & clientes['Recencia_Dias'].between(*rango_recencia)
]

st.sidebar.markdown("---")
st.sidebar.write(f"**{len(filtrado):,}** de {len(clientes):,} clientes seleccionados")
st.sidebar.download_button("⬇️ Descargar base filtrada (CSV)",
                           data=filtrado.to_csv(index=False).encode('utf-8-sig'),
                           file_name='clientes_filtrados.csv', mime='text/csv')

if filtrado.empty:
    st.warning("Ningún cliente cumple los filtros seleccionados. Ajusta los filtros del panel lateral.")
    st.stop()

tab1, tab2 = st.tabs(["📊 Resumen ejecutivo y KPIs", "📋 Detalle de clientes"])

# 2. Pestaña 1: resumen ejecutivo y KPIs
with tab1:
    # Tarjetas de métricas (la variación se compara con el total de la cartera)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total de clientes seleccionados", f"{len(filtrado):,}",
              f"{len(filtrado) / len(clientes) * 100:.1f} % de la cartera", delta_color="off")
    k2.metric("Gasto promedio (USD)", f"{filtrado['Gasto_Total_USD'].mean():,.0f}",
              f"{filtrado['Gasto_Total_USD'].mean() - clientes['Gasto_Total_USD'].mean():+,.0f} vs. total")
    k3.metric("Recencia media (días)", f"{filtrado['Recencia_Dias'].mean():.0f}",
              f"{filtrado['Recencia_Dias'].mean() - clientes['Recencia_Dias'].mean():+.0f} vs. total",
              delta_color="inverse")
    k4.metric("Satisfacción promedio", f"{filtrado['Puntaje_Satisfaccion'].mean():.2f}",
              f"{filtrado['Puntaje_Satisfaccion'].mean() - clientes['Puntaje_Satisfaccion'].mean():+.2f} vs. total")

    # Tabla resumen comparativa por clúster
    st.subheader("Resumen comparativo por segmento")
    resumen = (filtrado.groupby('Segmento')
                       .agg(Clientes=('CustomerID', 'count'),
                            Gasto_Promedio_USD=('Gasto_Total_USD', 'mean'),
                            Recencia_Media_Dias=('Recencia_Dias', 'mean'),
                            Frecuencia_Media=('Frecuencia_Compras', 'mean'),
                            Satisfaccion_Promedio=('Puntaje_Satisfaccion', 'mean'))
                       .round(1)
                       .reset_index())
    resumen = resumen.merge(perfiles[['Segmento', 'Descripcion', 'Oferta']], on='Segmento', how='left')
    resumen = resumen.rename(columns={'Gasto_Promedio_USD': 'Gasto promedio (USD)',
                                      'Recencia_Media_Dias': 'Recencia media (días)',
                                      'Frecuencia_Media': 'Frecuencia media',
                                      'Satisfaccion_Promedio': 'Satisfacción promedio',
                                      'Descripcion': 'Descripción',
                                      'Oferta': 'Oferta comercial'})
    st.dataframe(resumen, hide_index=True, use_container_width=True,
                 column_config={'Descripción': st.column_config.TextColumn(width='large'),
                                'Oferta comercial': st.column_config.TextColumn(width='large')})

    # Gráficos
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Composición de la cartera")
        dimension = st.radio("Ver composición por", ["Pais", "Categoria_Favorita"], horizontal=True,
                             format_func=lambda x: "País" if x == "Pais" else "Categoría favorita")
        composicion = filtrado.groupby([dimension, 'Segmento']).size().reset_index(name='Clientes')
        fig_comp = px.bar(composicion, x=dimension, y='Clientes', color='Segmento',
                          color_discrete_map=COLORES, barmode='stack',
                          labels={'Pais': 'País', 'Categoria_Favorita': 'Categoría favorita'})
        fig_comp.update_layout(height=420, xaxis={'categoryorder': 'total descending'})
        st.plotly_chart(fig_comp, use_container_width=True)

    with c2:
        st.subheader("Clientes por segmento")
        por_segmento = filtrado['Segmento'].value_counts().reset_index()
        por_segmento.columns = ['Segmento', 'Clientes']
        fig_seg = px.pie(por_segmento, names='Segmento', values='Clientes', hole=0.5,
                         color='Segmento', color_discrete_map=COLORES)
        fig_seg.update_layout(height=420)
        st.plotly_chart(fig_seg, use_container_width=True)

# 3. Pestaña 2: detalle de los clientes filtrados
with tab2:
    st.subheader("Clientes seleccionados")
    columnas = ['CustomerID', 'Segmento', 'Pais', 'Categoria_Favorita', 'Canal_Principal',
                'Antiguedad_Meses', 'Recencia_Dias', 'Frecuencia_Compras', 'Gasto_Total_USD',
                'Articulos_Por_Orden', 'Descuento_Promedio_Pct', 'Puntaje_Satisfaccion']
    st.dataframe(filtrado[columnas], hide_index=True, use_container_width=True, height=500)
