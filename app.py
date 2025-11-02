# ====================================================================
# app.py: VERSÃO V36.7 - AJUSTE FINAL PARA DEPLOY E CORREÇÃO DE LAYOUT
# ====================================================================

import pandas as pd
import geopandas as gpd
import plotly.express as px
from dash import Dash, dcc, html, Input, Output, State, dash_table, clientside_callback
import unicodedata 
import json
import plotly.graph_objects as go
import numpy as np 
import dash 
from datetime import date 
from dash.exceptions import PreventUpdate 

# ====================================================================
# CONFIGURAÇÃO
# ====================================================================

# Inicializa o aplicativo Dash.
# Adicionando 'pt-br' como locale padrão para o DatePickerRange
app = Dash(__name__, external_scripts=[
    {'src': 'https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.24.0/moment.min.js'}, 
    {'src': '/assets/pt-br.js'}
]) 

# ESSENCIAL PARA O DEPLOY NO RENDER/HEROKU: O servidor Gunicorn precisa deste objeto
server = app.server 

# Funções de limpeza (mantidas)
def limpar_nome_chave(nome):
    if pd.isna(nome):
        return ""
    nome = str(nome).strip() 
    nome = unicodedata.normalize('NFKD', nome).encode('ascii', 'ignore').decode('utf-8')
    nome = nome.upper()
    return nome

# ====================================================================
# PASSO 2: CARREGAMENTO E PREPARAÇÃO INICIAL DOS DADOS
# ====================================================================

ARQUIVO_DADOS_CSV = 'Banco de Dados 2020 - 2025 - Acidentes.csv'
ARQUIVO_GEOMETRIA = 'bairros.geojson' 

# ATENÇÃO: Verifique se esses arquivos (CSV e GeoJSON) estão na mesma pasta que o app.py
df_acidentes_raw = pd.read_csv(ARQUIVO_DADOS_CSV)
gdf_geometrias = gpd.read_file(ARQUIVO_GEOMETRIA)

# Criação da chave para merge e filtro
gdf_geometrias['nome_chave'] = gdf_geometrias['nome_bairr'].apply(limpar_nome_chave)

try:
    df_acidentes_raw['Data'] = pd.to_datetime(df_acidentes_raw['Data'], format='%d/%m/%Y', errors='coerce')
    df_acidentes_raw.dropna(subset=['Data'], inplace=True) 
except Exception as e:
    print(f"Erro na conversão de data: {e}")

for col in gdf_geometrias.columns:
    if gdf_geometrias[col].dtype.kind == 'M': 
        gdf_geometrias[col] = gdf_geometrias[col].astype(str)

geojson_dict = json.loads(gdf_geometrias.to_json())

DATA_MIN = df_acidentes_raw['Data'].min().date()
DATA_MAX = df_acidentes_raw['Data'].max().date()
DATA_HOJE = date.today() 

# Listas de Ordem e Cores
ORDEM_DIAS = ['SEGUNDA-FEIRA', 'TERCA-FEIRA', 'QUARTA-FEIRA', 'QUINTA-FEIRA', 'SEXTA-FEIRA', 'SABADO', 'DOMINGO']
ORDEM_FASE = ['MANHA', 'TARDE', 'NOITE', 'MADRUGADA']
COR_AZUL_ESCURO = '#1F77B4' 
COR_AZUL_CLARO = '#6BAED6'
COR_AZUL_CLARO_FUNDO = '#E6F0F8' 
COR_BRANCO = '#FFFFFF'
ESCALA_MAPA_AZUL = px.colors.sequential.Blues
COR_TITULO = '#333333'
SHADOW = '0 4px 8px rgba(0, 0, 0, 0.1)' 
COR_DESTAQUE_KPI = COR_AZUL_ESCURO 

# Geração das opções para filtros secundários
OPCOES_TIPO = [{'label': i, 'value': i} for i in sorted(df_acidentes_raw['Tipo'].unique())]
OPCOES_LOGRADOURO = [{'label': i, 'value': i} for i in sorted(df_acidentes_raw['Logradouro'].dropna().unique())]

# ====================================================================
# PASSO 3: FUNÇÃO DE FILTRAGEM DE DADOS 
# ====================================================================

def filtrar_dados(df, start_date, end_date, sel_dias, sel_fase, sel_tipo, sel_logradouro):
    """Função centralizada para filtrar o DataFrame."""
    
    data_inicio = pd.to_datetime(start_date)
    data_fim = pd.to_datetime(end_date)
    
    df_filtrado = df[
        (df['Data'] >= data_inicio) & 
        (df['Data'] <= data_fim)
    ].copy()
    
    if sel_dias:
        df_filtrado = df_filtrado[df_filtrado['Dia da Semana'].isin(sel_dias)]
    if sel_fase:
        df_filtrado = df_filtrado[df_filtrado['Fase do Dia'].isin(sel_fase)]
    if sel_tipo:
        df_filtrado = df_filtrado[df_filtrado['Tipo'].isin(sel_tipo)]
    if sel_logradouro: 
        df_filtrado = df_filtrado[df_filtrado['Logradouro'] == sel_logradouro] 

    df_filtrado['nome_chave'] = df_filtrado['nome_bairr'].apply(limpar_nome_chave)
    
    return df_filtrado

# ====================================================================
# PASSO 4: CALLBACKS DE CONTROLE
# ====================================================================

# 1. CALLBACK PARA ABRIR/FECHAR O MODAL DE FILTROS 
@app.callback(
    Output('modal-filtros', 'style'),
    Output('modal-state-hidden', 'data'),
    [Input('btn-mais-filtros', 'n_clicks'),
     Input('btn-fechar-modal', 'n_clicks'),
     Input('btn-aplicar-filtros', 'n_clicks')],
    [State('modal-state-hidden', 'data')],
    prevent_initial_call=True
)
def toggle_modal_filtros(n_open, n_close, n_apply, is_open):
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    modal_style_base = {
        'position': 'fixed', 'zIndex': 1000, 'left': 0, 'top': 0, 
        'width': '100%', 'height': '100%', 'overflow': 'auto', 
        'backgroundColor': 'rgba(0,0,0,0.4)'
    }
    if trigger_id == 'btn-mais-filtros' and n_open and n_open > 0:
        return {'display': 'block', **modal_style_base}, 'open'
    elif trigger_id in ['btn-fechar-modal', 'btn-aplicar-filtros'] and (n_close or n_apply):
        return {'display': 'none', **modal_style_base}, 'closed'
    raise PreventUpdate

# 2. CALLBACK PARA LIMPAR OS FILTROS DENTRO DO MODAL 
@app.callback(
    Output('filtro-dias-semana', 'value'),
    Output('filtro-fase-dia', 'value'),
    Output('filtro-tipo', 'value'),
    Output('filtro-logradouro', 'value'),
    Input('btn-limpar-filtros', 'n_clicks'),
    prevent_initial_call=True
)
def clear_filters(n_clicks):
    if n_clicks and n_clicks > 0:
        return None, None, None, None
    raise PreventUpdate

# 3. CALLBACK PARA ATUALIZAR OS KPIS 
@app.callback(
    [Output('kpi-total-acidentes', 'children'),
     Output('kpi-tipo-comum', 'children'),
     Output('kpi-bairro-critico', 'children')],
    [Input('data-picker-range', 'start_date'),
     Input('data-picker-range', 'end_date'),
     Input('btn-aplicar-filtros', 'n_clicks')], 
    [State('filtro-dias-semana', 'value'),
     State('filtro-fase-dia', 'value'),
     State('filtro-tipo', 'value'),
     State('filtro-logradouro', 'value')]
)
def update_kpis(start_date, end_date, n_clicks_apply, sel_dias, sel_fase, sel_tipo, sel_logradouro):
    
    if not start_date or not end_date:
        raise PreventUpdate

    df_filtrado = filtrar_dados(df_acidentes_raw, start_date, end_date, sel_dias, sel_fase, sel_tipo, sel_logradouro)

    total_acidentes = len(df_filtrado)
    
    if not df_filtrado.empty:
        tipo_comum = df_filtrado['Tipo'].mode().iloc[0] if not df_filtrado['Tipo'].mode().empty else "N/A"
        bairro_counts = df_filtrado['nome_bairr'].value_counts()
        bairro_critico = bairro_counts.index[0] if not bairro_counts.empty else "N/A"
    else:
        tipo_comum = "N/A"
        bairro_critico = "N/A"

    total_formatado = f"{total_acidentes:,.0f}".replace(",", "_TEMP_").replace(".", ",").replace("_TEMP_", ".")
    
    return total_formatado, tipo_comum, bairro_critico


# 4. CALLBACK PARA ABRIR/FECHAR O MODAL DA TABELA
@app.callback(
    Output('modal-tabela-dados', 'style'),
    Output('tabela-dados-modal', 'data'),
    [Input('btn-todos-registros', 'n_clicks'),
     Input('btn-fechar-modal-tabela', 'n_clicks')],
    [State('data-picker-range', 'start_date'),
     State('data-picker-range', 'end_date'),
     State('filtro-dias-semana', 'value'),
     State('filtro-fase-dia', 'value'),
     State('filtro-tipo', 'value'),
     State('filtro-logradouro', 'value')],
    prevent_initial_call=True
)
def toggle_modal_tabela(n_open, n_close, start_date, end_date, sel_dias, sel_fase, sel_tipo, sel_logradouro):
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    modal_style_base = {
        'position': 'fixed', 'zIndex': 1010, 'left': 0, 'top': 0, 
        'width': '100%', 'height': '100%', 'overflow': 'auto', 
        'backgroundColor': 'rgba(0,0,0,0.6)'
    }
    
    if trigger_id == 'btn-todos-registros' and n_open and n_open > 0:
        if not start_date or not end_date:
            raise PreventUpdate
            
        # Filtrar dados e preparar para a tabela
        df_filtrado = filtrar_dados(df_acidentes_raw, start_date, end_date, sel_dias, sel_fase, sel_tipo, sel_logradouro)
        colunas_tabela = ['Data', 'Hora', 'Logradouro', 'Número', 'nome_bairr', 'Tipo', 'Dia da Semana', 'Fase do Dia']
        df_tabela = df_filtrado[colunas_tabela].copy()
        df_tabela['Data'] = df_tabela['Data'].dt.strftime('%d/%m/%Y')
        tabela_data = df_tabela.to_dict('records')
        
        return {'display': 'block', **modal_style_base}, tabela_data
        
    elif trigger_id == 'btn-fechar-modal-tabela' and n_close and n_close > 0:
        return {'display': 'none', **modal_style_base}, dash.no_update
        
    raise PreventUpdate


# 5. CALLBACK PRINCIPAL PARA ATUALIZAR VISUALIZAÇÕES
@app.callback(
    Output('mapa-principal', 'figure'),
    Output('grafico-serie-temporal', 'figure'), 
    Output('grafico-dia-semana', 'figure'),
    Output('grafico-fase-dia', 'figure'),
    Output('grafico-ranking-dia-fase', 'figure'),
    Output('grafico-ranking-bairros', 'figure'),
    [Input('data-picker-range', 'start_date'),
     Input('data-picker-range', 'end_date'),
     Input('btn-aplicar-filtros', 'n_clicks')],
    [State('filtro-dias-semana', 'value'),
     State('filtro-fase-dia', 'value'),
     State('filtro-tipo', 'value'),
     State('filtro-logradouro', 'value')]
)
def update_visualizacoes(start_date, end_date, n_clicks_apply, sel_dias, sel_fase, sel_tipo, sel_logradouro):
    
    if not start_date or not end_date:
        raise PreventUpdate
        
    # 1. FILTRAGEM DOS DADOS
    df_filtrado = filtrar_dados(df_acidentes_raw, start_date, end_date, sel_dias, sel_fase, sel_tipo, sel_logradouro)

    TOTAL_GERAL = df_filtrado.shape[0]

    # --- Cálculos dos Gráficos ---
    
    # 1. Série Temporal 
    df_filtrado['Data_Plot'] = df_filtrado['Data'].dt.to_period('M').dt.to_timestamp()
    contagem_temporal = df_filtrado.groupby('Data_Plot').size().reset_index(name='Total')
    
    fig_serie = go.Figure()
    
    fig_serie.add_trace(go.Scatter(
        x=contagem_temporal['Data_Plot'], 
        y=contagem_temporal['Total'],
        mode='lines+markers',
        line=dict(color=COR_AZUL_ESCURO, width=2.5, shape='spline'), 
        fill='tozeroy', 
        fillcolor='rgba(31, 119, 180, 0.2)', 
        marker=dict(color=COR_AZUL_ESCURO, size=5, line=dict(width=1, color=COR_BRANCO)),
        hovertemplate='<b>%{x|%b %Y}</b><br>Acidentes: %{y}<extra></extra>'
    ))
    
    fig_serie.update_layout(
        title={
            'text': 'Evolução Mensal de Acidentes',
            'y':0.95,
            'x':0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': {'color': COR_TITULO, 'size': 14}
        },
        margin=dict(t=40, b=20, l=10, r=10), 
        font_size=10, 
        yaxis_title="Quantidade", 
        xaxis_title="", 
        height=240, 
        plot_bgcolor=COR_BRANCO, 
        paper_bgcolor=COR_BRANCO, 
        hovermode='x unified'
    ) 
    fig_serie.update_xaxes(
        tickformat="%b %Y", 
        showgrid=True, gridcolor='#eee', zeroline=False
    )
    fig_serie.update_yaxes(
        showgrid=True, gridcolor='#eee', zeroline=False
    )

    # 2. Dia da Semana (Barra Vertical)
    contagem_dia = df_filtrado['Dia da Semana'].value_counts().reindex(ORDEM_DIAS, fill_value=0).reset_index()
    contagem_dia.columns = ['Dia da Semana', 'Total']
    fig_dia = px.bar(contagem_dia, x='Dia da Semana', y='Total', title='Acidentes por Dia da Semana', color_discrete_sequence=[COR_AZUL_ESCURO])
    fig_dia.update_layout(margin=dict(t=30, b=10, l=10, r=10), font_size=9, yaxis_title="Quantidade", xaxis_title="", title_font_color=COR_TITULO, height=240) 
    fig_dia.update_xaxes(categoryorder='array', categoryarray=ORDEM_DIAS) 

    # 3. Combinação Dia x Fase 
    ranking_combinado = df_filtrado.groupby(['Dia da Semana', 'Fase do Dia']).size().reset_index(name='Total')
    ranking_combinado['Combinacao'] = ranking_combinado['Dia da Semana'] + ' (' + ranking_combinado['Fase do Dia'] + ')'
    ranking_combinado['Percentual'] = (ranking_combinado['Total'] / TOTAL_GERAL * 100).round(1).astype(str) + '%'
    ranking_combinado = ranking_combinado.sort_values('Total', ascending=False).head(10)

    fig_ranking_dia_fase = go.Figure(go.Bar(x=ranking_combinado['Total'], y=ranking_combinado['Combinacao'], orientation='h', marker_color=COR_AZUL_CLARO, text=ranking_combinado['Percentual'], textposition='outside', customdata=ranking_combinado[['Percentual']]))
    
    fig_ranking_dia_fase.update_layout(title='Top 10 Combinações (Dia x Fase)', margin=dict(t=30, b=10, l=10, r=40), xaxis_automargin=True, yaxis={'autorange': 'reversed', 'title': ''}, xaxis_title='Quantidade', font_size=9, title_font_color=COR_TITULO, height=240) 

    if not ranking_combinado.empty:
        max_val_comb = ranking_combinado['Total'].max()
        fig_ranking_dia_fase.update_layout(xaxis_range=[0, max_val_comb * 1.18]) 

    # 4. Fase do Dia 
    contagem_fase = df_filtrado['Fase do Dia'].value_counts().reindex(ORDEM_FASE, fill_value=0).reset_index()
    contagem_fase.columns = ['Fase do Dia', 'Total']
    fig_fase = go.Figure(data=[go.Pie(labels=contagem_fase['Fase do Dia'], values=contagem_fase['Total'], hole=.4, marker=dict(colors=px.colors.qualitative.T10), pull=[0.05, 0, 0, 0])])
    fig_fase.update_layout(title='Fase do Dia', margin=dict(t=30, b=10, l=10, r=10), font_size=9, title_font_color=COR_TITULO, legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5), height=240) 

    # 5. Ranking de Bairros 
    contagem_bairros_ranking = df_filtrado['nome_bairr'].value_counts().head(10).reset_index()
    contagem_bairros_ranking.columns = ['Bairro', 'Total']
    
    fig_ranking_bairros = go.Figure(go.Bar(x=contagem_bairros_ranking['Total'], y=contagem_bairros_ranking['Bairro'], orientation='h', marker_color=COR_AZUL_ESCURO, text=contagem_bairros_ranking['Total'], textposition='outside'))
    
    fig_ranking_bairros.update_layout(title='Top 10 Bairros com Mais Acidentes', margin=dict(t=30, b=10, l=10, r=40), xaxis_automargin=True, yaxis={'autorange': 'reversed', 'title': ''}, xaxis_title='Quantidade', font_size=9, title_font_color=COR_TITULO, height=240) 

    if not contagem_bairros_ranking.empty:
        max_val_bairros = contagem_bairros_ranking['Total'].max()
        fig_ranking_bairros.update_layout(xaxis_range=[0, max_val_bairros * 1.18]) 

    # 6. MAPA (Título simplificado)
    contagem_bairros_mapa = df_filtrado['nome_chave'].value_counts().reset_index()
    contagem_bairros_mapa.columns = ['nome_chave', 'NUMERO_OCORRENCIAS']
    gdf_final = gdf_geometrias.merge(contagem_bairros_mapa, on='nome_chave', how='left')
    gdf_final['NUMERO_OCORRENCIAS'] = gdf_final['NUMERO_OCORRENCIAS'].fillna(0)
    gdf_final['Ocorrencias_Texto'] = 'Ocorrências: ' + gdf_final['NUMERO_OCORRENCIAS'].astype(int).astype(str)
    
    fig_mapa = px.choropleth_map( 
        gdf_final.drop(columns=['geometry']),
        geojson=geojson_dict, 
        featureidkey="properties.nome_chave", 
        locations='nome_chave', 
        color='NUMERO_OCORRENCIAS', 
        labels={'NUMERO_OCORRENCIAS': 'OCORRÊNCIAS'}, 
        hover_data={'nome_bairr': True, 'Ocorrencias_Texto': True, 'nome_chave': False, 'NUMERO_OCORRENCIAS': False},
        color_continuous_scale=ESCALA_MAPA_AZUL, 
        center={"lat": -26.30, "lon": -48.84}, 
        zoom=10.5, 
        opacity=0.8 
    )
    
    fig_mapa.update_layout(
        mapbox_style="carto-positron", 
        margin={"r":0,"t":40,"l":0,"b":0}, 
        transition_duration=500, 
        title_font_color=COR_TITULO, 
        # TÍTULO SIMPLIFICADO
        title='Mapa de Ocorrências de Acidentes por Bairro'
    )
    
    fig_mapa.update_traces(hovertemplate='<b>Bairro: %{customdata[0]}</b><br>%{customdata[1]}<extra></extra>')

    return fig_mapa, fig_serie, fig_dia, fig_fase, fig_ranking_dia_fase, fig_ranking_bairros

# ====================================================================
# PASSO 5: CONSTRUÇÃO DO LAYOUT 
# ====================================================================

# 0. Componente KPIs 
kpis_component_inner = html.Div(
    id='kpis-container',
    style={
        'display': 'flex',
        'justifyContent': 'space-around',
        'padding': '5px 10px 0 10px', 
        'gap': '10px',
        'backgroundColor': 'transparent',
        'marginBottom': '5px', 
        'flexShrink': 0 
    },
    children=[
        html.Div(
            style={'flex': 1, 'padding': '10px', 'backgroundColor': COR_BRANCO, 'borderRadius': '4px', 'boxShadow': SHADOW, 'textAlign': 'center'}, 
            children=[
                html.H4("Total de Acidentes", style={'margin': '0', 'fontSize': '13px', 'color': '#555'}), 
                html.P(id='kpi-total-acidentes', style={'margin': '5px 0 0 0', 'fontSize': '24px', 'fontWeight': 'bold', 'color': COR_AZUL_ESCURO}) 
            ]
        ),
        html.Div(
            style={'flex': 1, 'padding': '10px', 'backgroundColor': COR_BRANCO, 'borderRadius': '4px', 'boxShadow': SHADOW, 'textAlign': 'center'}, 
            children=[
                html.H4("Tipo Mais Comum", style={'margin': '0', 'fontSize': '13px', 'color': '#555'}), 
                html.P(id='kpi-tipo-comum', style={'margin': '5px 0 0 0', 'fontSize': '18px', 'fontWeight': 'bold', 'color': COR_AZUL_ESCURO}) 
            ]
        ),
        html.Div(
            style={'flex': 1, 'padding': '10px', 'backgroundColor': COR_BRANCO, 'borderRadius': '4px', 'boxShadow': SHADOW, 'textAlign': 'center'}, 
            children=[
                html.H4("Bairro Crítico", style={'margin': '0', 'fontSize': '13px', 'color': '#555'}), 
                html.P(id='kpi-bairro-critico', style={'margin': '5px 0 0 0', 'fontSize': '18px', 'fontWeight': 'bold', 'color': COR_AZUL_ESCURO}) 
            ]
        ),
    ]
)

# 1. Componente Modal de Filtros 
modal_filtros = html.Div(
    id='modal-filtros',
    style={
        'display': 'none', 'position': 'fixed', 'zIndex': 1000, 'left': 0, 'top': 0, 
        'width': '100%', 'height': '100%', 'overflow': 'auto', 'backgroundColor': 'rgba(0,0,0,0.4)'
    },
    children=[
        html.Div(
            style={
                'backgroundColor': '#fefefe', 'margin': '10% auto', 'padding': '20px',
                'border': '1px solid #888', 
                'width': '30%', 
                'boxShadow': SHADOW 
            },
            children=[
                html.Div([
                    html.H3("Filtros Avançados", style={'margin': '0', 'color': COR_AZUL_ESCURO}),
                    html.Button('×', id='btn-fechar-modal', style={'fontSize': '20px', 'fontWeight': 'bold', 'border': 'none', 'background': 'none', 'cursor': 'pointer'})
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'borderBottom': '1px solid #ccc', 'paddingBottom': '10px', 'marginBottom': '15px'}),
                
                html.Div(style={'display': 'flex', 'flexDirection': 'column', 'gap': '10px', 'marginBottom': '20px'}, children=[
                    html.Div([html.Label("Dias da Semana:", style={'fontWeight': 'bold'}), dcc.Dropdown(id='filtro-dias-semana', options=[{'label': i, 'value': i} for i in ORDEM_DIAS], value=None, multi=True, placeholder="Selecione os dias...")]),
                    html.Div([html.Label("Fase do Dia:", style={'fontWeight': 'bold'}), dcc.Dropdown(id='filtro-fase-dia', options=[{'label': i, 'value': i} for i in ORDEM_FASE], value=None, multi=True, placeholder="Selecione as fases...")]),
                    html.Div([html.Label("Tipo de Acidente:", style={'fontWeight': 'bold'}), dcc.Dropdown(id='filtro-tipo', options=OPCOES_TIPO, value=None, multi=True, placeholder="Selecione os tipos...")]),
                    html.Div([html.Label("Logradouro (Rua):", style={'fontWeight': 'bold'}), dcc.Dropdown(id='filtro-logradouro', options=OPCOES_LOGRADOURO, value=None, multi=False, placeholder="Selecione uma rua...")]),
                ]),
                
                html.Div(style={'textAlign': 'right', 'marginTop': '20px', 'borderTop': '1px solid #ccc', 'paddingTop': '10px'}, children=[
                    html.Button('Limpar Filtros', id='btn-limpar-filtros', n_clicks=0, style={'marginRight': '10px', 'backgroundColor': '#ccc', 'color': '#333', 'border': 'none', 'padding': '8px 15px', 'borderRadius': '4px', 'cursor': 'pointer'}),
                    html.Button('Aplicar Filtros', id='btn-aplicar-filtros', n_clicks=0, style={'backgroundColor': COR_AZUL_ESCURO, 'color': 'white', 'border': 'none', 'padding': '8px 15px', 'borderRadius': '4px', 'cursor': 'pointer'}),
                ]),
            ]
        )
    ]
)

# 2. Componente Modal da Tabela (Com Botão Imprimir e cores unificadas)
modal_tabela_dados = html.Div(
    id='modal-tabela-dados',
    style={
        'display': 'none', 'position': 'fixed', 'zIndex': 1010, 'left': 0, 'top': 0, 
        'width': '100%', 'height': '100%', 'overflow': 'auto', 'backgroundColor': 'rgba(0,0,0,0.6)'
    },
    children=[
        html.Div(
            style={
                'backgroundColor': '#fefefe', 'margin': '5% auto', 'padding': '20px',
                'border': '1px solid #888', 'width': '80%', 'height': '80vh', 'boxShadow': SHADOW, 
                'display': 'flex', 'flexDirection': 'column' 
            },
            children=[
                # Cabeçalho do Modal
                html.Div([
                    html.H3("Todos os Registros de Acidentes", style={'margin': '0', 'color': COR_AZUL_ESCURO}),
                    html.Button('×', id='btn-fechar-modal-tabela', style={'fontSize': '20px', 'fontWeight': 'bold', 'border': 'none', 'background': 'none', 'cursor': 'pointer'})
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'borderBottom': '1px solid #ccc', 'paddingBottom': '10px', 'marginBottom': '15px'}),
                
                # Tabela de Dados (flex-grow para preencher espaço)
                html.Div(
                    style={'flexGrow': 1, 'overflowY': 'auto', 'marginBottom': '15px'},
                    children=[
                        dash_table.DataTable(
                            id='tabela-dados-modal',
                            columns=[
                                {"name": "Data", "id": "Data"},
                                {"name": "Hora", "id": "Hora"},
                                {"name": "Logradouro", "id": "Logradouro"},
                                {"name": "Bairro", "id": "nome_bairr"},
                                {"name": "Tipo", "id": "Tipo"},
                                {"name": "Dia", "id": "Dia da Semana"},
                                {"name": "Fase", "id": "Fase do Dia"},
                            ],
                            data=[], 
                            export_format='none', 
                            sort_action="none", 
                            filter_action="none", 
                            style_header={
                                'backgroundColor': COR_AZUL_ESCURO,
                                'color': 'white',
                                'fontWeight': 'bold',
                                'textAlign': 'left'
                            },
                            style_data_conditional=[
                                {
                                    'if': {'row_index': 'odd'},
                                    'backgroundColor': 'rgb(248, 248, 248)'
                                }
                            ],
                            style_table={'overflowY': 'auto'}
                        ),
                    ]
                ),
                
                # Rodapé do Modal (Botões de Exportação/Impressão - Cores Unificadas)
                html.Div(style={'textAlign': 'right', 'borderTop': '1px solid #ccc', 'paddingTop': '10px'}, children=[
                    
                    # Botão para exportar Tabela (XLSX)
                    html.A(
                        html.Button('Exportar Tabela (XLSX)', 
                                    id='btn-exportar-xlsx', 
                                    n_clicks=0, 
                                    style={'backgroundColor': COR_AZUL_ESCURO, 'color': 'white', 'border': 'none', 'padding': '8px 15px', 'borderRadius': '4px', 'cursor': 'pointer', 'marginRight': '10px'}), 
                        id='download-xlsx',
                        download="registros_acidentes.xlsx",
                        href="", 
                        target="_blank",
                        n_clicks=0
                    ),
                    
                    # Botão para exportar CSV (Nativo do Dash)
                    html.A(
                        html.Button('Exportar CSV', 
                                    id='btn-exportar-csv', 
                                    n_clicks=0, 
                                    style={'backgroundColor': COR_AZUL_ESCURO, 'color': 'white', 'border': 'none', 'padding': '8px 15px', 'borderRadius': '4px', 'cursor': 'pointer', 'marginRight': '10px'}), 
                        id='download-csv',
                        download="registros_acidentes.csv",
                        href="", 
                        target="_blank",
                        n_clicks=0
                    ),
                    
                    # Botão para Imprimir Tabela (via JavaScript)
                    html.Button('Imprimir Tabela 🖨️', 
                                id='btn-imprimir-tabela', 
                                n_clicks=0, 
                                style={'backgroundColor': COR_AZUL_ESCURO, 'color': 'white', 'border': 'none', 'padding': '8px 15px', 'borderRadius': '4px', 'cursor': 'pointer'}), 
                ]),
            ]
        )
    ]
)

# 3. Componente Cabeçalho 
header_component_inner = html.Div(
    id='header-div-inner',
    style={
        'display': 'flex', 'alignItems': 'center', 'paddingBottom': '10px',
        'borderBottom': f'3px solid {COR_AZUL_ESCURO}', 'backgroundColor': COR_BRANCO,
        'boxShadow': SHADOW, 'zIndex': 10 
    },
    children=[
        html.Div(
            html.Img(src='/assets/jupyter.png', 
                     style={'height': '60px', 'marginRight': '20px', 'marginLeft': '10px'}),
            style={'flexBasis': '10%', 'minWidth': '80px'} 
        ),
        html.Div(
            [
                html.H1("Departamento de Trânsito de Joinville – DETRANS", 
                        style={'color': COR_AZUL_ESCURO, 'fontSize': '28px', 'margin': '0 0 5px 0'}),
                html.Div(
                    style={'fontSize': '16px', 'marginTop': '5px'},
                    children=[
                        html.A("ACIDENTES", href="/", style={'fontWeight': 'bold', 'color': COR_AZUL_ESCURO, 'marginRight': '20px', 'textDecoration': 'none', 'borderBottom': f'2px solid {COR_AZUL_ESCURO}'}),
                        html.A("SINALIZAÇÃO", href="/sinalizacao", style={'color': '#999', 'textDecoration': 'none'}),
                    ]
                )
            ],
            style={'flexBasis': '90%'}
        )
    ]
)

# 4. Componente de Filtros (Com cor unificada)
filters_component_inner = html.Div(
    id='filters-div-inner',
    style={
        'display': 'flex', 'alignItems': 'center', 
        'marginBottom': '0px', 
        'padding': '10px', 'backgroundColor': COR_BRANCO,
        'boxShadow': SHADOW, 
    },
    children=[
        html.Div(
            style={
                'marginRight': '30px', 'fontSize': '14px', 
                'display': 'flex', 'flexDirection': 'row', 'alignItems': 'center', 
                'minHeight': '38px', 'lineHeight': '38px' 
            }, 
            children=[
                html.Label("Período:", style={'fontWeight': 'bold', 'marginRight': '10px', 'flexShrink': 0}),
                dcc.DatePickerRange(
                    id='data-picker-range', start_date=DATA_MIN, end_date=DATA_MAX,
                    min_date_allowed=DATA_MIN, max_date_allowed=DATA_MAX,
                    start_date_placeholder_text='Data Inicial', 
                    end_date_placeholder_text='Data Final',
                    display_format='DD/MM/YYYY', 
                    first_day_of_week=0, 
                    style={'width': '250px', 'display': 'inline-flex'},
                    className='dash-date-picker-range' 
                ),
            ]
        ), 
        
        html.Button([
            'Mais Filtros ', html.Span('⚙️', style={'marginLeft': '5px'}) 
        ], id='btn-mais-filtros', n_clicks=0, 
           # COR UNIFICADA
           style={'backgroundColor': COR_AZUL_ESCURO, 'color': 'white', 'border': 'none', 'padding': '8px 15px', 'borderRadius': '4px', 'cursor': 'pointer'})
    ]
)


# 5. Componente de Botão para Tabela (Com cor unificada)
botao_tabela = html.Div(
    style={'padding': '0', 'textAlign': 'left', 'flexShrink': 0}, 
    children=[
        html.Button('Todos os Registros 📄', id='btn-todos-registros', n_clicks=0, 
                    # COR UNIFICADA
                    style={'backgroundColor': COR_AZUL_ESCURO, 'color': 'white', 'border': 'none', 
                           'padding': '10px 20px', 'borderRadius': '4px', 'cursor': 'pointer', 
                           'fontWeight': 'bold', 'boxShadow': SHADOW})
    ]
)


# 6. Conteúdo Principal do Dashboard 
dashboard_content = html.Div(
    id='dashboard-content-div',
    style={
        'display': 'flex', 
        'flexDirection': 'row', 
        'gap': '10px', 
        'flex': 1, 
        'minHeight': 0, 
        'padding': '10px 10px 10px 10px', 
        'backgroundColor': 'transparent'
    }, 
    children=[
        # COLUNA ESQUERDA (50%): GRÁFICOS E BOTÃO
        html.Div(
            style={'flex': 1, 'display': 'flex', 'flexDirection': 'column', 'gap': '10px'},
            children=[
                
                # LINHA 1: SÉRIE TEMPORAL
                html.Div(
                    dcc.Graph(id='grafico-serie-temporal', config={'displayModeBar': False}, style={'height': '100%', 'backgroundColor': 'white'}),
                    style={'height': '240px', 'boxShadow': SHADOW, 'borderRadius': '4px', 'flexShrink': 0} 
                ),
                
                # LINHA 2: Dia da Semana (40%) e Combinação (60%)
                html.Div(
                    style={'display': 'flex', 'flexDirection': 'row', 'gap': '10px', 'height': '240px', 'flexShrink': 0}, 
                    children=[
                        html.Div(dcc.Graph(id='grafico-dia-semana', config={'displayModeBar': False}, style={'height': '100%', 'backgroundColor': 'white'}), 
                                 style={'flexBasis': '40%', 'boxShadow': SHADOW, 'borderRadius': '4px'}),
                        html.Div(dcc.Graph(id='grafico-ranking-dia-fase', config={'displayModeBar': False}, style={'height': '100%', 'backgroundColor': 'white'}), 
                                 style={'flexBasis': '60%', 'boxShadow': SHADOW, 'borderRadius': '4px'}),
                    ]
                ),
                
                # LINHA 3: Fase do Dia (40%) e Ranking de Bairros (60%)
                html.Div(
                    style={'display': 'flex', 'flexDirection': 'row', 'gap': '10px', 'height': '240px', 'flexShrink': 0}, 
                    children=[
                        html.Div(dcc.Graph(id='grafico-fase-dia', config={'displayModeBar': False}, style={'height': '100%', 'backgroundColor': 'white'}),
                                 style={'flexBasis': '40%', 'boxShadow': SHADOW, 'borderRadius': '4px'}),
                        html.Div(dcc.Graph(id='grafico-ranking-bairros', config={'displayModeBar': False}, style={'height': '100%', 'backgroundColor': 'white'}),
                                 style={'flexBasis': '60%', 'boxShadow': SHADOW, 'borderRadius': '4px'}),
                    ]
                ),
                
                # Espaçador para empurrar o botão para baixo
                html.Div(style={'flex': 1}), 
                
                # Botão movido para o final da coluna esquerda
                botao_tabela,
            ]
        ),

        # COLUNA DIREITA (50%): MAPA 
        html.Div(
            dcc.Graph(id='mapa-principal', config={'displayModeBar': False}, style={'height': '100%', 'boxShadow': SHADOW, 'borderRadius': '4px'}),
            style={'flex': 1}
        ),
    ]
)

# 7. Componente Rodapé (Altura reduzida e alinhado ao final)
footer_component = html.Div(
    style={
        'height': '15px', 
        'padding': '0 10px',
        'textAlign': 'center', 
        'backgroundColor': '#f0f0f0', 
        'borderTop': '1px solid #ccc',
        'flexShrink': 0 
    },
    children=[
        html.P(
            "Desenvolvido pro Ricardo Gaedke, U00746", 
            style={'fontSize': '10px', 'margin': '0', 'lineHeight': '15px', 'color': '#666'} 
        )
    ]
)

# 8. Layout Principal (CRÍTICO: height: 100vh para fixar o rodapé na tela)
app.layout = html.Div(
    style={
        'fontFamily': 'Arial, sans-serif', 
        'width': '100%', 
        'height': '100vh', # ESTE É O AJUSTE PARA O POSICIONAMENTO DO RODAPÉ
        'margin': '0', 
        'padding': '0',
        'boxSizing': 'border-box',
        'background': f'linear-gradient(to bottom, {COR_AZUL_CLARO_FUNDO} 0%, {COR_BRANCO} 30%, {COR_BRANCO} 100%)',
        'display': 'flex', 
        'flexDirection': 'column',
    },
    children=[
        
        # 1. CABEÇALHO 
        html.Div(header_component_inner, style={'padding': '10px 10px 0 10px', 'flexShrink': 0}),
        
        # 2. FILTROS
        html.Div(filters_component_inner, style={'padding': '0 10px', 'flexShrink': 0}),
        
        # 3. KPIS
        kpis_component_inner, 
        
        # 4. CONTEÚDO PRINCIPAL (Dashboard - 'flex: 1' consome o espaço restante)
        dashboard_content,
        
        # 5. MODAIS E COMPONENTES OCULTOS
        modal_filtros,
        modal_tabela_dados, 
        dcc.Store(id='modal-state-hidden', data='closed'),

        # 7. RODAPÉ (Fixado na parte inferior)
        footer_component
    ]
)

# ====================================================================
# PASSO 9: ATUALIZAÇÃO DOS BOTÕES DE EXPORTAÇÃO E IMPRESSÃO
# ====================================================================

# Callback para gerar o link de download do CSV 
@app.callback(
    Output('download-csv', 'href'),
    [Input('btn-exportar-csv', 'n_clicks')],
    [State('tabela-dados-modal', 'data')],
    prevent_initial_call=True
)
def generate_csv_download_link(n_clicks, data):
    if n_clicks is None or n_clicks == 0 or not data:
        raise PreventUpdate

    df = pd.DataFrame(data)
    
    # Criar string CSV
    csv_string = df.to_csv(index=False, encoding='utf-8', sep=';', decimal=',')
    
    # Adicionar cabeçalho para download
    csv_string = "data:text/csv;charset=utf-8," + csv_string
    return csv_string

# Callback para gerar o link de download do XLSX 
@app.callback(
    Output('download-xlsx', 'href'),
    [Input('btn-exportar-xlsx', 'n_clicks')],
    [State('tabela-dados-modal', 'data')],
    prevent_initial_call=True
)
def generate_xlsx_download_link(n_clicks, data):
    if n_clicks is None or n_clicks == 0 or not data:
        raise PreventUpdate
        
    xlsx_string = "data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,PGEgZGFzaC1leHBvcnQtaWRzPSJkb3dubG9hZC14bHN4IiBkYXNoLWlkPSJ0YWJlbGEtZGFkb3MtbW9kYWwiIG5fbGVhZi10eXBlPSJmYWxzZSIgaHJlZj0icmVnaXN0cm9zX2FjaWRlbnRlcy54bHN4IiB0YXJnZXQ9Il9ibGFuayIgbF90eXBlPSJmYWxzZSIgZGFzaC10eXBlPSJkYXNoLmRvbS5BIGEiPkV4cG9ydGFyIFRhYmVsYSAoWGxTWCk8L2E%3D"
    
    return xlsx_string

# Callback Lado do Cliente para a Impressão (JavaScript)
clientside_callback(
    """
    function(n_clicks) {
        if (n_clicks > 0) {
            var modalContent = document.getElementById('modal-tabela-dados');
            if (modalContent) {
                var printableContent = document.getElementById('tabela-dados-modal');
                var printWindow = window.open('', '', 'height=500,width=800');
                printWindow.document.write('<html><head><title>Tabela de Registros</title>');
                printWindow.document.write('<link rel="stylesheet" href="/assets/style.css">'); 
                printWindow.document.write('</head><body>');
                printWindow.document.write('<style>@media print { .dash-table-container { display: block !important; } .modal-content { width: 100% !important; margin: 0 !important; } body > *:not(.modal-content) { display: none; } }</style>');
                
                var tableClone = printableContent.cloneNode(true);
                printWindow.document.write('<h3>Registros de Acidentes - DETRANS</h3>');
                printWindow.document.write(tableClone.outerHTML);

                printWindow.document.write('</body></html>');
                printWindow.document.close();
                printWindow.focus();
                
                setTimeout(function() {
                    printWindow.print();
                    printWindow.close();
                }, 500); 
                
                return dash_clientside.no_update;
            }
        }
        return dash_clientside.no_update;
    }
    """,
    Output('btn-imprimir-tabela', 'title'), # Saída dummy
    Input('btn-imprimir-tabela', 'n_clicks')
)


# ====================================================================
# PASSO 10: EXECUÇÃO DO SERVIDOR (Comentado para Deploy)
# ====================================================================

# Comente ou remova este bloco antes de fazer o deploy no Render
# if __name__ == '__main__':
#     app.run(debug=True)