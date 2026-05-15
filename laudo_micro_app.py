import streamlit as st
import anthropic
import json
import re
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime

st.set_page_config(
    page_title="Análise de Laudo Microbiológico — IN 161/2022 ANVISA",
    page_icon="🔬",
    layout="wide",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.main .block-container{padding-top:1.2rem;padding-bottom:2rem}
.resultado-conforme{background:#E1F5EE;border-left:5px solid #1D9E75;border-radius:8px;padding:16px 20px;margin:10px 0}
.resultado-nao-conforme{background:#FCEBEB;border-left:5px solid #E24B4A;border-radius:8px;padding:16px 20px;margin:10px 0}
.resultado-alerta{background:#FAEEDA;border-left:5px solid #EF9F27;border-radius:8px;padding:16px 20px;margin:10px 0}
.parametro-card{background:#F8F8F6;border:1px solid #E8E8E4;border-radius:8px;padding:12px 16px;margin:6px 0}
.header-box{background:linear-gradient(135deg,#1a3a5c,#2d6a9f);color:white;border-radius:12px;padding:24px 28px;margin-bottom:20px}
div[data-testid="metric-container"]{background:#F8F8F6;border:1px solid #E8E8E4;border-radius:10px;padding:12px 16px}
.hist-card{background:white;border:1px solid #E8E8E4;border-radius:10px;padding:14px 18px;margin:8px 0;cursor:pointer}
.hist-card:hover{border-color:#2d6a9f;box-shadow:0 2px 8px rgba(0,0,0,0.08)}
.kpi-conforme{background:#E1F5EE;border:1px solid #9FE1CB;border-radius:10px;padding:14px;text-align:center}
.kpi-naoconf{background:#FCEBEB;border:1px solid #F7C1C1;border-radius:10px;padding:14px;text-align:center}
.kpi-atencao{background:#FAEEDA;border:1px solid #FAC775;border-radius:10px;padding:14px;text-align:center}
.kpi-total{background:#E6F1FB;border:1px solid #B5D4F4;border-radius:10px;padding:14px;text-align:center}
</style>
""", unsafe_allow_html=True)

# ── Header ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div class='header-box'>
  <h1 style='margin:0;font-size:24px'>🔬 Análise de Laudo Microbiológico</h1>
  <p style='margin:6px 0 0;opacity:0.85;font-size:14px'>
    Interpretação automática com base na <b>Instrução Normativa nº 161, de 01/07/2022 — ANVISA</b>
  </p>
</div>
""", unsafe_allow_html=True)

# ── Session state init ─────────────────────────────────────────────────────────
if "historico" not in st.session_state:
    st.session_state["historico"] = []   # lista de dicts com todos os laudos analisados
if "api_key" not in st.session_state:
    st.session_state["api_key"] = ""

# ── Categorias ─────────────────────────────────────────────────────────────────
CATEGORIAS = {
    "Selecione a categoria...": "",
    "🥩 Carnes — Carne fresca (resfriada/congelada)": "carnes_frescas",
    "🥩 Carnes — Carne moída fresca": "carne_moida_fresca",
    "🥩 Carnes — Produtos cárneos cozidos (presunto, mortadela)": "carneos_cozidos",
    "🥩 Carnes — Produtos cárneos curados/defumados (salame, linguiça crua)": "carneos_curados",
    "🥩 Carnes — Hambúrguer e similares (crus)": "hamburguer_cru",
    "🥩 Carnes — Miúdos e vísceras frescos": "miudos_frescos",
    "🐔 Aves — Carcaça de frango inteira/corte resfriado ou congelado": "frango_carcaca",
    "🐔 Aves — Produtos de aves cozidos": "aves_cozidos",
    "🐟 Pescados — Peixes frescos/resfriados/congelados": "peixes_frescos",
    "🐟 Pescados — Crustáceos e moluscos frescos/congelados": "crustaceos_moluscos",
    "🐟 Pescados — Pescados beneficiados/processados cozidos": "pescados_cozidos",
    "🥛 Laticínios — Leite pasteurizado": "leite_pasteurizado",
    "🥛 Laticínios — Leite UHT": "leite_uht",
    "🥛 Laticínios — Queijos de alta umidade (minas frescal, ricota)": "queijo_alta_umidade",
    "🥛 Laticínios — Queijos de média umidade (muçarela, prato)": "queijo_media_umidade",
    "🥛 Laticínios — Queijos de baixa umidade (parmesão, provolone)": "queijo_baixa_umidade",
    "🥛 Laticínios — Manteiga": "manteiga",
    "🥛 Laticínios — Iogurte e leites fermentados": "iogurte",
    "🥛 Laticínios — Sorvete e gelados comestíveis": "sorvete",
    "🥛 Laticínios — Leite em pó": "leite_po",
    "🥚 Ovos — Ovos in natura (com casca)": "ovos_in_natura",
    "🥚 Ovos — Ovos líquidos pasteurizados": "ovos_liquidos",
    "🥚 Ovos — Maionese e molhos à base de ovos": "maionese",
    "🌾 Cereais — Farinha de trigo, milho, mandioca": "farinhas",
    "🌾 Cereais — Massas alimentícias secas": "massas_secas",
    "🌾 Cereais — Massas frescas (pasta fresca, nhoque)": "massas_frescas",
    "🌾 Cereais — Pão, biscoito e produtos de panificação": "panificacao",
    "🥗 Vegetais — Frutas e vegetais frescos minimamente processados": "vegetais_minimamente_processados",
    "🥗 Vegetais — Sucos de frutas pasteurizados": "sucos_pasteurizados",
    "🥗 Vegetais — Polpas de frutas congeladas": "polpas_frutas",
    "🥗 Vegetais — Conservas vegetais": "conservas_vegetais",
    "🍯 Açúcares — Mel de abelha": "mel",
    "🍯 Açúcares — Chocolates e produtos de cacau": "chocolates",
    "🍯 Açúcares — Doces em massa (goiabada, marmelada)": "doces_massa",
    "🧃 Bebidas — Água mineral / potável envasada": "agua_mineral",
    "🧃 Bebidas — Refrigerantes": "refrigerantes",
    "🧃 Bebidas — Cervejas e chopes": "cervejas",
    "🧃 Bebidas — Bebidas lácteas e achocolatados": "bebidas_lacteas",
    "🍱 Prontos — Refeições e pratos prontos refrigerados": "refeicoes_prontas",
    "🍱 Prontos — Salgados fritos/assados (coxinha, empanado)": "salgados",
    "🍱 Prontos — Molhos, temperos e condimentos prontos": "molhos_condimentos",
    "🍱 Prontos — Sanduíches e lanches prontos": "sanduiches",
    "👶 Especiais — Alimentos infantis (papinhas, cereais p/ bebê)": "alimentos_infantis",
    "💊 Especiais — Suplementos alimentares": "suplementos",
    "📦 Outros — Produto não listado / Outra categoria": "outros",
}

# ── System prompt ──────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """Você é um especialista em microbiologia de alimentos e legislação sanitária brasileira, com profundo conhecimento da Instrução Normativa nº 161, de 01 de julho de 2022 (ANVISA), que estabelece os padrões microbiológicos para alimentos.

Analise laudos microbiológicos e retorne SEMPRE um JSON válido com esta estrutura exata:
{
  "parecer_geral": "CONFORME" | "NÃO CONFORME" | "ATENÇÃO",
  "resumo_executivo": "2-3 frases com o veredito",
  "produto_identificado": "nome do produto",
  "legislacao_aplicavel": "IN/RDC específica da IN 161/2022",
  "parametros": [
    {
      "microorganismo": "nome",
      "resultado_laudo": "valor",
      "unidade": "UFC/g, NMP/g, etc.",
      "limite_legal": "valor máximo IN 161/2022",
      "situacao": "CONFORME" | "NÃO CONFORME" | "ATENÇÃO" | "NÃO PREVISTO",
      "observacao": "explicação técnica"
    }
  ],
  "conclusao_tecnica": "parecer detalhado (3-5 parágrafos) com fundamentação legal",
  "acoes_recomendadas": ["ação 1", "ação 2"],
  "risco_saude_publica": "BAIXO" | "MÉDIO" | "ALTO" | "CRÍTICO",
  "base_legal": "citação específica da IN 161/2022"
}

REGRAS: Use sempre os limites da IN 161/2022. Cite artigos/anexos quando possível. RETORNE APENAS O JSON."""

# ── Helpers ────────────────────────────────────────────────────────────────────
CL_COLOR  = {"CONFORME":"#1D9E75","NÃO CONFORME":"#E24B4A","ATENÇÃO":"#EF9F27","NÃO PREVISTO":"#888888"}
CL_BG     = {"CONFORME":"#E1F5EE","NÃO CONFORME":"#FCEBEB","ATENÇÃO":"#FAEEDA","NÃO PREVISTO":"#F0F0F0"}
RISCO_COR = {"BAIXO":"#1D9E75","MÉDIO":"#EF9F27","ALTO":"#E24B4A","CRÍTICO":"#7B0000"}

def cor_situacao(s):
    return CL_COLOR.get(s,"#888"), CL_BG.get(s,"#F0F0F0"), {"CONFORME":"✅","NÃO CONFORME":"❌","ATENÇÃO":"⚠️","NÃO PREVISTO":"ℹ️"}.get(s,"ℹ️")

def analisar_laudo(api_key, texto_laudo, categoria, nome_produto):
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=[{"role":"user","content":
            f"Categoria: {categoria}\nProduto: {nome_produto or 'Não informado'}\n\nLAUDO:\n{texto_laudo}\n\nRetorne o parecer em JSON."}]
    )
    raw = msg.content[0].text.strip()
    raw = re.sub(r"^```json\s*","",raw); raw = re.sub(r"^```\s*","",raw); raw = re.sub(r"\s*```$","",raw)
    return json.loads(raw)

def gerar_parecer_txt(r, categoria, data_analise):
    txt = f"""PARECER TÉCNICO MICROBIOLÓGICO
Gerado em: {data_analise}
Base legal: IN nº 161/2022 — ANVISA

{'='*60}
RESULTADO GERAL: {r.get('parecer_geral','—')}
Produto: {r.get('produto_identificado','—')}
Categoria: {categoria}
Risco à saúde pública: {r.get('risco_saude_publica','—')}

RESUMO:
{r.get('resumo_executivo','—')}

PARÂMETROS ANALISADOS:
{'='*60}
"""
    for p in r.get("parametros",[]):
        txt += f"\nMicrorganismo: {p.get('microorganismo','—')}\n"
        txt += f"  Resultado:    {p.get('resultado_laudo','—')} {p.get('unidade','')}\n"
        txt += f"  Limite legal: {p.get('limite_legal','—')}\n"
        txt += f"  Situação:     {p.get('situacao','—')}\n"
        txt += f"  Observação:   {p.get('observacao','—')}\n"
    txt += f"\n{'='*60}\nCONCLUSÃO TÉCNICA:\n{r.get('conclusao_tecnica','—')}\n\n"
    txt += f"BASE LEGAL:\n{r.get('base_legal','—')}\n\nAÇÕES RECOMENDADAS:\n"
    for i,a in enumerate(r.get("acoes_recomendadas",[]),1):
        txt += f"{i}. {a}\n"
    return txt

# ── ABAS PRINCIPAIS ────────────────────────────────────────────────────────────
tab_analise, tab_historico, tab_dashboard, tab_sobre, tab_ajuda = st.tabs([
    "🔬 Nova Análise",
    "📁 Histórico de Laudos",
    "📊 Dashboard de Controle",
    "📋 Sobre a IN 161/2022",
    "❓ Como usar",
])

# ══════════════════════════════════════════════════════════════════════════════
# ABA 1 — NOVA ANÁLISE
# ══════════════════════════════════════════════════════════════════════════════
with tab_analise:
    col_form, col_resultado = st.columns([1, 1.3])

    with col_form:
        st.markdown("### 📝 Dados do Laudo")

        with st.expander("🔑 Chave de API Anthropic", expanded=not st.session_state.get("api_key")):
            api_key_input = st.text_input("Chave de API", type="password",
                value=st.session_state["api_key"], placeholder="sk-ant-...",
                help="Obtenha em https://console.anthropic.com")
            if api_key_input:
                st.session_state["api_key"] = api_key_input
                st.success("✅ Chave salva")

        st.divider()

        # Identificação do laudo
        col_a, col_b = st.columns(2)
        with col_a:
            nome_produto = st.text_input("Nome do produto", placeholder="Ex: Queijo Minas Frescal")
            fornecedor   = st.text_input("Fornecedor / Fabricante", placeholder="Ex: Laticínios ABC")
        with col_b:
            lote         = st.text_input("Lote / Identificação", placeholder="Ex: L2026001")
            data_coleta  = st.date_input("Data de coleta", value=datetime.today())

        laboratorio = st.text_input("Laboratório responsável", placeholder="Ex: LabMicro Ltda")

        categoria_selecionada = st.selectbox(
            "📦 Categoria do produto (IN 161/2022)",
            options=list(CATEGORIAS.keys()),
        )

        st.divider()

        metodo = st.radio("Inserir laudo:", ["✏️ Digitar / Colar", "📄 Upload .txt"], horizontal=True)
        texto_laudo = ""

        if metodo == "✏️ Digitar / Colar":
            texto_laudo = st.text_area("Resultados do laudo microbiológico", height=280,
                placeholder="""Exemplo:
Produto: Queijo Minas Frescal
Data de coleta: 10/05/2026

Resultados:
- Coliformes Termotolerantes (45°C): 5,2 x 10² UFC/g
- Staphylococcus aureus coagulase positiva: < 1,0 x 10² UFC/g
- Salmonella spp. /25g: Ausência
- Listeria monocytogenes /25g: Ausência
- Bolores e leveduras: 2,1 x 10³ UFC/g""")
        else:
            arq = st.file_uploader("Upload do laudo (.txt)", type=["txt"])
            if arq:
                texto_laudo = arq.read().decode("utf-8", errors="ignore")
                st.success(f"✅ {arq.name} carregado")
                with st.expander("👁️ Visualizar"):
                    st.text(texto_laudo[:2000]+("..." if len(texto_laudo)>2000 else ""))

        st.divider()
        botao = st.button("🔬 Analisar Laudo", type="primary", use_container_width=True,
            disabled=(not texto_laudo.strip() or categoria_selecionada=="Selecione a categoria..."))

        if not st.session_state["api_key"]:
            st.warning("⚠️ Informe sua chave de API.")
        if categoria_selecionada == "Selecione a categoria...":
            st.info("ℹ️ Selecione a categoria do produto.")

    with col_resultado:
        st.markdown("### 📊 Parecer Técnico")

        if botao:
            if not st.session_state["api_key"]:
                st.error("❌ Informe a chave de API.")
            elif not texto_laudo.strip():
                st.error("❌ Insira o conteúdo do laudo.")
            else:
                with st.spinner("🔄 Analisando com base na IN 161/2022 da ANVISA..."):
                    try:
                        resultado = analisar_laudo(
                            st.session_state["api_key"],
                            texto_laudo, categoria_selecionada, nome_produto
                        )
                        # Salva no histórico
                        entrada = {
                            "id":           len(st.session_state["historico"]) + 1,
                            "data_analise": datetime.now().strftime("%d/%m/%Y %H:%M"),
                            "data_coleta":  data_coleta.strftime("%d/%m/%Y"),
                            "produto":      nome_produto or resultado.get("produto_identificado","—"),
                            "fornecedor":   fornecedor or "—",
                            "lote":         lote or "—",
                            "laboratorio":  laboratorio or "—",
                            "categoria":    categoria_selecionada,
                            "parecer":      resultado.get("parecer_geral","—"),
                            "risco":        resultado.get("risco_saude_publica","—"),
                            "n_parametros": len(resultado.get("parametros",[])),
                            "n_nconf":      sum(1 for p in resultado.get("parametros",[]) if p["situacao"]=="NÃO CONFORME"),
                            "resultado":    resultado,
                            "texto_laudo":  texto_laudo,
                        }
                        st.session_state["historico"].append(entrada)
                        st.session_state["ultimo_resultado"] = resultado
                        st.session_state["ultimo_meta"]      = entrada
                    except json.JSONDecodeError:
                        st.error("❌ Erro ao interpretar resposta da IA. Tente novamente.")
                        st.stop()
                    except Exception as e:
                        st.error(f"❌ Erro na API: {str(e)}")
                        st.stop()

        if "ultimo_resultado" in st.session_state:
            r    = st.session_state["ultimo_resultado"]
            meta = st.session_state.get("ultimo_meta",{})
            pg   = r.get("parecer_geral","ATENÇÃO")

            if pg == "CONFORME":
                st.markdown(f"<div class='resultado-conforme'><b style='font-size:18px'>✅ LAUDO CONFORME</b><br><span style='font-size:13px'>{r.get('resumo_executivo','')}</span></div>", unsafe_allow_html=True)
            elif pg == "NÃO CONFORME":
                st.markdown(f"<div class='resultado-nao-conforme'><b style='font-size:18px'>❌ LAUDO NÃO CONFORME</b><br><span style='font-size:13px'>{r.get('resumo_executivo','')}</span></div>", unsafe_allow_html=True)
            else:
                st.markdown(f"<div class='resultado-alerta'><b style='font-size:18px'>⚠️ ATENÇÃO — VERIFICAR</b><br><span style='font-size:13px'>{r.get('resumo_executivo','')}</span></div>", unsafe_allow_html=True)

            params = r.get("parametros",[])
            m1,m2,m3,m4 = st.columns(4)
            m1.metric("Parâmetros", len(params))
            m2.metric("✅ Conformes", sum(1 for p in params if p["situacao"]=="CONFORME"))
            m3.metric("❌ Não conf.", sum(1 for p in params if p["situacao"]=="NÃO CONFORME"))
            m4.metric("⚠️ Atenção",  sum(1 for p in params if p["situacao"]=="ATENÇÃO"))

            st.markdown(f"**Produto:** {r.get('produto_identificado','—')} &nbsp;|&nbsp; **Risco:** `{r.get('risco_saude_publica','—')}` &nbsp;|&nbsp; **Legislação:** {r.get('legislacao_aplicavel','IN 161/2022')}")
            st.divider()

            st.markdown("#### 🧪 Parâmetros")
            for p in params:
                cor, bg, icone = cor_situacao(p.get("situacao",""))
                st.markdown(f"""<div class='parametro-card'>
                  <div style='display:flex;justify-content:space-between;align-items:center'>
                    <b style='font-size:14px'>{icone} {p.get('microorganismo','—')}</b>
                    <span style='background:{bg};color:{cor};padding:3px 10px;border-radius:12px;font-size:11px;font-weight:700'>{p.get('situacao','—')}</span>
                  </div>
                  <div style='display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:8px;font-size:13px'>
                    <div><span style='color:#888'>Resultado:</span> <b>{p.get('resultado_laudo','—')} {p.get('unidade','')}</b></div>
                    <div><span style='color:#888'>Limite legal:</span> <b>{p.get('limite_legal','—')}</b></div>
                  </div>
                  <div style='font-size:12px;color:#555;margin-top:6px'>{p.get('observacao','')}</div>
                </div>""", unsafe_allow_html=True)

            st.divider()
            with st.expander("📋 Conclusão técnica completa", expanded=True):
                st.markdown(r.get("conclusao_tecnica","—"))
                st.markdown(f"**Base legal:** {r.get('base_legal','—')}")

            acoes = r.get("acoes_recomendadas",[])
            if acoes:
                with st.expander("🎯 Ações recomendadas"):
                    for i,a in enumerate(acoes,1):
                        st.markdown(f"**{i}.** {a}")

            st.divider()
            ec1, ec2 = st.columns(2)
            with ec1:
                st.download_button("⬇️ Baixar parecer (.txt)",
                    data=gerar_parecer_txt(r, meta.get("categoria",""), meta.get("data_analise","")),
                    file_name=f"parecer_{datetime.now().strftime('%Y%m%d_%H%M')}.txt",
                    mime="text/plain", use_container_width=True)
            with ec2:
                st.download_button("⬇️ Baixar JSON",
                    data=json.dumps(r, ensure_ascii=False, indent=2),
                    file_name=f"parecer_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
                    mime="application/json", use_container_width=True)
        else:
            st.info("👈 Preencha o formulário e clique em **Analisar Laudo**.")
            st.markdown("""
**O que esta ferramenta faz:**
- 🔍 Lê os resultados do laudo microbiológico
- 📏 Compara com os limites da IN 161/2022 ANVISA
- ✅ Emite parecer de conformidade por parâmetro
- 📋 Gera conclusão técnica com fundamentação legal
- 🎯 Sugere ações corretivas quando necessário
- 📁 Salva automaticamente no histórico
            """)

# ══════════════════════════════════════════════════════════════════════════════
# ABA 2 — HISTÓRICO DE LAUDOS
# ══════════════════════════════════════════════════════════════════════════════
with tab_historico:
    historico = st.session_state["historico"]

    if not historico:
        st.info("📭 Nenhum laudo analisado ainda. Vá para **Nova Análise** para começar.")
    else:
        st.markdown(f"### 📁 Histórico — {len(historico)} laudos analisados")

        # Filtros
        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            filtro_parecer = st.multiselect("Filtrar por parecer",
                ["CONFORME","NÃO CONFORME","ATENÇÃO"], default=[])
        with fc2:
            filtro_risco = st.multiselect("Filtrar por risco",
                ["BAIXO","MÉDIO","ALTO","CRÍTICO"], default=[])
        with fc3:
            busca = st.text_input("🔍 Buscar por produto / lote / fornecedor", placeholder="Digite...")

        # Aplica filtros
        filtrado = historico.copy()
        if filtro_parecer:
            filtrado = [h for h in filtrado if h["parecer"] in filtro_parecer]
        if filtro_risco:
            filtrado = [h for h in filtrado if h["risco"] in filtro_risco]
        if busca:
            b = busca.lower()
            filtrado = [h for h in filtrado if
                b in h["produto"].lower() or
                b in h["lote"].lower() or
                b in h["fornecedor"].lower()]

        st.markdown(f"**{len(filtrado)} resultado(s) encontrado(s)**")
        st.divider()

        # Exportar tudo
        if filtrado:
            df_export = pd.DataFrame([{
                "ID":           h["id"],
                "Data Análise": h["data_analise"],
                "Data Coleta":  h["data_coleta"],
                "Produto":      h["produto"],
                "Fornecedor":   h["fornecedor"],
                "Lote":         h["lote"],
                "Laboratório":  h["laboratorio"],
                "Parecer":      h["parecer"],
                "Risco":        h["risco"],
                "Parâmetros":   h["n_parametros"],
                "Não Conformes":h["n_nconf"],
            } for h in filtrado])

            col_exp1, col_exp2, _ = st.columns([1,1,2])
            with col_exp1:
                st.download_button("⬇️ Exportar tabela (.csv)",
                    data=df_export.to_csv(index=False, encoding="utf-8-sig"),
                    file_name=f"historico_laudos_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv", use_container_width=True)
            with col_exp2:
                # JSON completo de todos os laudos
                st.download_button("⬇️ Exportar todos (JSON)",
                    data=json.dumps([h["resultado"] for h in filtrado], ensure_ascii=False, indent=2),
                    file_name=f"laudos_{datetime.now().strftime('%Y%m%d')}.json",
                    mime="application/json", use_container_width=True)

            st.divider()

        # Lista de cards
        for h in reversed(filtrado):
            pg    = h["parecer"]
            cor   = CL_COLOR.get(pg, "#888")
            bg    = CL_BG.get(pg, "#F0F0F0")
            icone = {"CONFORME":"✅","NÃO CONFORME":"❌","ATENÇÃO":"⚠️"}.get(pg,"ℹ️")
            risco_cor = RISCO_COR.get(h["risco"],"#888")

            with st.expander(
                f"{icone} **#{h['id']}** — {h['produto']} &nbsp;|&nbsp; "
                f"Lote: {h['lote']} &nbsp;|&nbsp; {h['data_analise']}",
                expanded=False
            ):
                c1, c2, c3, c4 = st.columns(4)
                c1.markdown(f"**Produto:** {h['produto']}")
                c2.markdown(f"**Fornecedor:** {h['fornecedor']}")
                c3.markdown(f"**Lote:** {h['lote']}")
                c4.markdown(f"**Laboratório:** {h['laboratorio']}")

                c5, c6, c7, c8 = st.columns(4)
                c5.markdown(f"**Data coleta:** {h['data_coleta']}")
                c6.markdown(f"**Data análise:** {h['data_analise']}")
                c7.markdown(
                    f"**Parecer:** <span style='background:{bg};color:{cor};"
                    f"padding:2px 8px;border-radius:8px;font-size:12px;font-weight:700'>"
                    f"{icone} {pg}</span>", unsafe_allow_html=True)
                c8.markdown(
                    f"**Risco:** <span style='color:{risco_cor};font-weight:700'>"
                    f"{h['risco']}</span>", unsafe_allow_html=True)

                st.markdown(f"**Resumo:** {h['resultado'].get('resumo_executivo','—')}")

                # Parâmetros resumidos
                params = h["resultado"].get("parametros",[])
                if params:
                    st.markdown("**Parâmetros:**")
                    cols = st.columns(min(len(params), 3))
                    for i, p in enumerate(params):
                        cor_p, bg_p, ic_p = cor_situacao(p.get("situacao",""))
                        cols[i % 3].markdown(
                            f"<div style='background:{bg_p};border-radius:6px;padding:6px 10px;margin:3px 0;font-size:12px'>"
                            f"{ic_p} <b>{p.get('microorganismo','—')}</b><br>"
                            f"<span style='color:#555'>{p.get('resultado_laudo','—')} {p.get('unidade','')}</span><br>"
                            f"<span style='color:{cor_p};font-weight:600'>{p.get('situacao','—')}</span>"
                            f"</div>", unsafe_allow_html=True)

                # Ações
                acoes = h["resultado"].get("acoes_recomendadas",[])
                if acoes and pg != "CONFORME":
                    st.markdown("**Ações recomendadas:**")
                    for i,a in enumerate(acoes,1):
                        st.markdown(f"  {i}. {a}")

                # Download individual
                dl1, dl2, _ = st.columns([1,1,2])
                with dl1:
                    st.download_button(f"⬇️ Parecer #{h['id']} (.txt)",
                        data=gerar_parecer_txt(h["resultado"], h["categoria"], h["data_analise"]),
                        file_name=f"parecer_{h['id']}_{h['produto'].replace(' ','_')}.txt",
                        mime="text/plain", use_container_width=True,
                        key=f"dl_txt_{h['id']}")
                with dl2:
                    st.download_button(f"⬇️ JSON #{h['id']}",
                        data=json.dumps(h["resultado"], ensure_ascii=False, indent=2),
                        file_name=f"laudo_{h['id']}.json",
                        mime="application/json", use_container_width=True,
                        key=f"dl_json_{h['id']}")

# ══════════════════════════════════════════════════════════════════════════════
# ABA 3 — DASHBOARD DE CONTROLE
# ══════════════════════════════════════════════════════════════════════════════
with tab_dashboard:
    historico = st.session_state["historico"]

    if not historico:
        st.info("📭 Nenhum laudo analisado ainda. O dashboard será preenchido após as primeiras análises.")
    else:
        st.markdown("### 📊 Dashboard de Controle Microbiológico")

        total     = len(historico)
        n_conf    = sum(1 for h in historico if h["parecer"] == "CONFORME")
        n_nconf   = sum(1 for h in historico if h["parecer"] == "NÃO CONFORME")
        n_atencao = sum(1 for h in historico if h["parecer"] == "ATENÇÃO")
        tx_conf   = round(n_conf / total * 100) if total else 0
        tx_nconf  = round(n_nconf / total * 100) if total else 0

        # KPIs
        k1,k2,k3,k4 = st.columns(4)
        k1.markdown(f"<div class='kpi-total'><div style='font-size:11px;color:#185FA5;text-transform:uppercase;font-weight:700'>Total de laudos</div><div style='font-size:36px;font-weight:700;color:#185FA5'>{total}</div></div>", unsafe_allow_html=True)
        k2.markdown(f"<div class='kpi-conforme'><div style='font-size:11px;color:#0F6E56;text-transform:uppercase;font-weight:700'>✅ Conformes</div><div style='font-size:36px;font-weight:700;color:#0F6E56'>{n_conf}</div><div style='font-size:13px;color:#0F6E56'>{tx_conf}% do total</div></div>", unsafe_allow_html=True)
        k3.markdown(f"<div class='kpi-naoconf'><div style='font-size:11px;color:#A32D2D;text-transform:uppercase;font-weight:700'>❌ Não conformes</div><div style='font-size:36px;font-weight:700;color:#A32D2D'>{n_nconf}</div><div style='font-size:13px;color:#A32D2D'>{tx_nconf}% do total</div></div>", unsafe_allow_html=True)
        k4.markdown(f"<div class='kpi-atencao'><div style='font-size:11px;color:#854F0B;text-transform:uppercase;font-weight:700'>⚠️ Atenção</div><div style='font-size:36px;font-weight:700;color:#854F0B'>{n_atencao}</div></div>", unsafe_allow_html=True)

        st.markdown("")

        # Gráficos linha 1
        col_pizza, col_risco, col_tempo = st.columns([1, 1, 1.2])

        with col_pizza:
            st.markdown("##### Distribuição de pareceres")
            labels = ["Conforme","Não Conforme","Atenção"]
            values = [n_conf, n_nconf, n_atencao]
            colors = ["#1D9E75","#E24B4A","#EF9F27"]
            fig_p = go.Figure(go.Pie(
                labels=labels, values=values, hole=0.55,
                marker_colors=colors,
                textinfo="percent+label",
                hovertemplate="%{label}: %{value} laudos<extra></extra>",
            ))
            fig_p.update_layout(
                height=280, margin=dict(l=0,r=0,t=10,b=10),
                paper_bgcolor="white", showlegend=False,
                annotations=[dict(text=f"{tx_conf}%<br>conf.", x=0.5, y=0.5,
                    font_size=14, showarrow=False, font_color="#1D9E75")]
            )
            st.plotly_chart(fig_p, key="dash_pizza", use_container_width=True)

        with col_risco:
            st.markdown("##### Distribuição de risco")
            riscos = ["BAIXO","MÉDIO","ALTO","CRÍTICO"]
            vals_r = [sum(1 for h in historico if h["risco"]==r) for r in riscos]
            cores_r = ["#1D9E75","#EF9F27","#E24B4A","#7B0000"]
            fig_r = go.Figure(go.Bar(
                x=riscos, y=vals_r, marker_color=cores_r,
                text=vals_r, textposition="outside",
                hovertemplate="%{x}: %{y} laudos<extra></extra>",
            ))
            fig_r.update_layout(
                height=280, margin=dict(l=0,r=10,t=10,b=10),
                plot_bgcolor="white", paper_bgcolor="white",
                xaxis=dict(showgrid=False), yaxis=dict(showgrid=False, visible=False),
            )
            st.plotly_chart(fig_r, key="dash_risco", use_container_width=True)

        with col_tempo:
            st.markdown("##### Evolução temporal dos laudos")
            df_hist = pd.DataFrame(historico)
            df_hist["data_dt"] = pd.to_datetime(df_hist["data_analise"], format="%d/%m/%Y %H:%M")
            df_hist = df_hist.sort_values("data_dt")

            fig_t = go.Figure()
            for pg, cor, nome in [("CONFORME","#1D9E75","Conforme"),
                                   ("NÃO CONFORME","#E24B4A","Não Conforme"),
                                   ("ATENÇÃO","#EF9F27","Atenção")]:
                sub = df_hist[df_hist["parecer"]==pg]
                if not sub.empty:
                    fig_t.add_trace(go.Scatter(
                        x=sub["data_dt"], y=[1]*len(sub),
                        mode="markers", name=nome,
                        marker=dict(color=cor, size=14, symbol="circle"),
                        hovertemplate="%{text}<extra></extra>",
                        text=[f"{r['produto']}<br>{r['data_analise']}" for _,r in sub.iterrows()]
                    ))
            fig_t.update_layout(
                height=280, margin=dict(l=0,r=10,t=10,b=30),
                plot_bgcolor="white", paper_bgcolor="white",
                xaxis=dict(title="Data", showgrid=False),
                yaxis=dict(visible=False),
                legend=dict(orientation="h", y=-0.25),
            )
            st.plotly_chart(fig_t, key="dash_tempo", use_container_width=True)

        st.divider()

        # Gráficos linha 2
        col_prod, col_micro = st.columns([1, 1.2])

        with col_prod:
            st.markdown("##### Conformidade por produto")
            df_prod = pd.DataFrame(historico)
            prod_group = df_prod.groupby("produto")["parecer"].value_counts().unstack(fill_value=0)
            for col in ["CONFORME","NÃO CONFORME","ATENÇÃO"]:
                if col not in prod_group.columns:
                    prod_group[col] = 0

            fig_prod = go.Figure()
            for pg, cor, nome in [("CONFORME","#1D9E75","Conforme"),
                                   ("NÃO CONFORME","#E24B4A","Não Conforme"),
                                   ("ATENÇÃO","#EF9F27","Atenção")]:
                fig_prod.add_trace(go.Bar(
                    name=nome, x=prod_group.index,
                    y=prod_group[pg], marker_color=cor,
                    hovertemplate="%{x}<br>%{y} laudos<extra></extra>",
                ))
            fig_prod.update_layout(
                barmode="stack", height=300,
                margin=dict(l=0,r=10,t=10,b=60),
                plot_bgcolor="white", paper_bgcolor="white",
                xaxis=dict(tickangle=-30, showgrid=False),
                yaxis=dict(showgrid=False),
                legend=dict(orientation="h", y=-0.35),
            )
            st.plotly_chart(fig_prod, key="dash_prod", use_container_width=True)

        with col_micro:
            st.markdown("##### Microrganismos com mais não conformidades")
            micro_nconf = {}
            for h in historico:
                for p in h["resultado"].get("parametros",[]):
                    if p.get("situacao") == "NÃO CONFORME":
                        m = p.get("microorganismo","Desconhecido")
                        micro_nconf[m] = micro_nconf.get(m,0) + 1

            if micro_nconf:
                df_micro = pd.DataFrame(
                    sorted(micro_nconf.items(), key=lambda x: x[1], reverse=True)[:10],
                    columns=["Microrganismo","Ocorrências"]
                )
                fig_m = go.Figure(go.Bar(
                    x=df_micro["Ocorrências"], y=df_micro["Microrganismo"],
                    orientation="h", marker_color="#E24B4A",
                    text=df_micro["Ocorrências"], textposition="outside",
                    hovertemplate="%{y}: %{x} ocorrências<extra></extra>",
                ))
                fig_m.update_layout(
                    height=300, margin=dict(l=0,r=40,t=10,b=10),
                    plot_bgcolor="white", paper_bgcolor="white",
                    xaxis=dict(showgrid=False, visible=False),
                    yaxis=dict(title=""),
                )
                st.plotly_chart(fig_m, key="dash_micro", use_container_width=True)
            else:
                st.success("🎉 Nenhuma não conformidade registrada até o momento!")

        st.divider()

        # Tabela resumo completa
        st.markdown("##### Tabela consolidada")
        df_tabela = pd.DataFrame([{
            "#":             h["id"],
            "Data":          h["data_analise"],
            "Produto":       h["produto"],
            "Fornecedor":    h["fornecedor"],
            "Lote":          h["lote"],
            "Parecer":       h["parecer"],
            "Risco":         h["risco"],
            "Parâmetros":    h["n_parametros"],
            "Não Conformes": h["n_nconf"],
        } for h in historico])

        st.dataframe(df_tabela, use_container_width=True, hide_index=True,
            column_config={
                "Não Conformes": st.column_config.ProgressColumn(
                    "Não conformes", min_value=0,
                    max_value=max(h["n_parametros"] for h in historico),
                    format="%d"),
            })

        st.download_button("⬇️ Exportar tabela completa (.csv)",
            data=df_tabela.to_csv(index=False, encoding="utf-8-sig"),
            file_name=f"dashboard_laudos_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv")

# ══════════════════════════════════════════════════════════════════════════════
# ABA 4 — SOBRE
# ══════════════════════════════════════════════════════════════════════════════
with tab_sobre:
    st.markdown("""
## 📋 Instrução Normativa nº 161/2022 — ANVISA

A **IN nº 161, de 01 de julho de 2022**, estabelece os **padrões microbiológicos para alimentos** destinados ao consumo humano no Brasil, substituindo a RDC nº 12/2001.

### Principais microrganismos regulamentados

| Microrganismo | Significado |
|---|---|
| Salmonella spp. | Patogênico — ausência obrigatória em muitos alimentos |
| Listeria monocytogenes | Patogênico — ausência em prontos para consumo |
| Escherichia coli | Indicador de contaminação fecal |
| Coliformes Termotolerantes | Indicador de higiene no processamento |
| Staphylococcus aureus | Produtor de toxinas |
| Bacillus cereus | Esporo-formador — controle em produtos específicos |
| Bolores e leveduras | Indicadores de qualidade |
| Clostrídios sulfito-redutores | Controle em conservas e produtos cárneos |

### Planos de amostragem (2 e 3 classes)
- **n** = unidades amostradas &nbsp;|&nbsp; **c** = unidades aceitáveis entre m e M
- **m** = limite aceitável &nbsp;|&nbsp; **M** = limite máximo (acima = não conforme)

> 📌 [IN nº 161/2022 no Diário Oficial](https://www.in.gov.br/web/dou/-/instrucao-normativa-in-n-161-de-1-de-julho-de-2022)
    """)

# ══════════════════════════════════════════════════════════════════════════════
# ABA 5 — COMO USAR
# ══════════════════════════════════════════════════════════════════════════════
with tab_ajuda:
    st.markdown("""
## ❓ Como usar

**1️⃣ Configure a chave de API**
- Acesse [console.anthropic.com](https://console.anthropic.com) → crie conta → gere chave (`sk-ant-...`)

**2️⃣ Preencha os dados do laudo**
- Produto, fornecedor, lote, data de coleta, laboratório
- Selecione a categoria correta (define os limites da IN 161/2022)

**3️⃣ Insira o laudo**
- Cole o texto ou faça upload de `.txt`

**4️⃣ Clique em Analisar**
- O parecer é gerado em segundos e salvo automaticamente no histórico

**5️⃣ Acompanhe no Dashboard**
- Veja gráficos de conformidade, risco, evolução temporal e microrganismos críticos

---
### ⚠️ Importante
> Esta ferramenta é um **auxílio técnico**. O parecer deve ser revisado por um responsável técnico habilitado. Não substitui laudo oficial de laboratório acreditado.

### 💰 Custo estimado
Cada análise usa ~2.000–4.000 tokens. Com Claude Opus: **~US$ 0,03–0,06 por análise**.
    """)

# ── Rodapé ──────────────────────────────────────────────────────────────────────
st.divider()
st.caption("🔬 Base legal: IN nº 161/2022 ANVISA · ⚠️ Não substitui laudo oficial nem análise de profissional habilitado")
