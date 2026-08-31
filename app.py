import streamlit as st
import pandas as pd
import os
from database import init_db, salvar_itens, carregar_dados, deletar_item, limpar_banco
from ai_extractor import extrair_dados_nota

# Configuração da página
st.set_page_config(
    page_title="Gestão Inteligente de Compras",
    page_icon="🛒",
    layout="wide"
)

# Inicializa o banco de dados
init_db()

st.title("🛒 Gestão Inteligente de Compras & Cotações")
st.caption("Compare preços de fornecedores (VALEX, AMÉRICA, etc.) e descubra onde comprar mais barato com Inteligência Artificial.")

# Menu na barra lateral
with st.sidebar:
    st.header("⚙️ Configurações")
    api_key_input = st.text_input("Chave API do Gemini (Opcional):", type="password", help="Substitui temporariamente a chave do arquivo .env")
    if api_key_input:
        os.environ["GEMINI_API_KEY"] = api_key_input

    st.markdown("---")
    st.subheader("📊 Visão Geral")
    df_tot = carregar_dados()
    st.metric("Produtos Cadastrados", len(df_tot))
    if not df_tot.empty:
        fornecedores_unicos = df_tot['fornecedor'].unique()
        st.write(f"**Fornecedores na Base:** {', '.join(fornecedores_unicos)}")

# Estrutura em Abas
tab1, tab2, tab3 = st.tabs([
    "📥 1. Importar Nota / Orçamento",
    "🔍 2. Pesquisar Produto & Melhor Preço",
    "📋 3. Cadastros Salvos & Histórico"
])

# ---------------------------------------------------------
# ABA 1: IMPORTAR NOTA / ORÇAMENTO
# ---------------------------------------------------------
with tab1:
    st.subheader("1. Selecione o Fornecedor e Envie o Orçamento")
    
    col1, col2 = st.columns([1, 2])
    with col1:
        fornecedor_selecionado = st.selectbox(
            "Selecione o Fornecedor:",
            ["VALEX", "AMÉRICA", "ECO", "OUTRO"],
            index=0
        )
        if fornecedor_selecionado == "OUTRO":
            fornecedor_selecionado = st.text_input("Digite o Nome do Fornecedor:", value="NOVO FORNECEDOR")

    with col2:
        uploaded_file = st.file_uploader(
            "Envie a Imagem (JPG, PNG) ou PDF do Orçamento/Carrinho:",
            type=["png", "jpg", "jpeg", "pdf"]
        )

    if uploaded_file is not None:
        if st.button("🚀 Processar Nota com IA", type="primary"):
            with st.spinner("Lendo a nota e identificando os preços com Gemini IA..."):
                try:
                    file_bytes = uploaded_file.read()
                    mime_type = uploaded_file.type
                    dados = extrair_dados_nota(file_bytes, mime_type)
                    
                    if dados:
                        st.session_state["itens_extraidos"] = dados
                        st.session_state["fornecedor_atual"] = fornecedor_selecionado
                        st.success(f"✅ {len(dados)} produtos identificados!")
                    else:
                        st.warning("Nenhum produto foi lido. Verifique se a imagem está legível.")
                except Exception as e:
                    st.error(f"Erro ao processar: {e}")

    # Exibição e Edição Pré-Salvar
    if "itens_extraidos" in st.session_state and st.session_state["itens_extraidos"]:
        st.markdown("---")
        st.subheader(f"2. Confirme e Edite os Dados Lidos ({st.session_state.get('fornecedor_atual', fornecedor_selecionado)})")
        st.info("💡 Você pode alterar nomes ou preços diretamente na tabela antes de salvar.")

        df_preview = pd.DataFrame(st.session_state["itens_extraidos"])
        
        # Tabela editável
        edited_df = st.data_editor(
            df_preview,
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "codigo_fornecedor": st.column_config.TextColumn("Código"),
                "descricao_original": st.column_config.TextColumn("Descrição na Nota"),
                "produto_padronizado": st.column_config.TextColumn("Produto Padronizado (Comparação)"),
                "unidade": st.column_config.TextColumn("Unidade"),
                "preco": st.column_config.NumberColumn("Preço (R$)", format="R$ %.2f")
            }
        )

        col_salvar, col_descartar = st.columns([1, 1])
        with col_salvar:
            if st.button("💾 CONFIRMAR E SALVAR NO BANCO DE DADOS", type="primary", use_container_width=True):
                itens_finais = edited_df.to_dict(orient="records")
                salvar_itens(st.session_state.get("fornecedor_atual", fornecedor_selecionado), itens_finais)
                st.success("🎉 Todos os produtos foram salvos no Banco de Dados com sucesso!")
                del st.session_state["itens_extraidos"]
                st.rerun()

        with col_descartar:
            if st.button("❌ Descartar", use_container_width=True):
                del st.session_state["itens_extraidos"]
                st.rerun()

# ---------------------------------------------------------
# ABA 2: PESQUISAR PRODUTO & MELHOR PREÇO (CRUZAMENTO DE DADOS)
# ---------------------------------------------------------
with tab2:
    st.subheader("🔍 Pesquisa e Comparativo de Preços")
    
    df_banco = carregar_dados()

    if df_banco.empty:
        st.info("O banco de dados está vazio. Importe pelo menos uma nota na Aba 1 para poder pesquisar.")
    else:
        # Obter lista de produtos em Ordem Alfabética
        produtos_alfabetico = sorted(df_banco["produto_padronizado"].dropna().unique().tolist())
        
        col_p1, col_p2 = st.columns([2, 1])
        
        with col_p1:
            produto_selecionado = st.selectbox(
                "Selecione um Produto na Lista (Ordem Alfabética):",
                options=["-- Selecione um produto --"] + produtos_alfabetico
            )
            
        with col_p2:
            busca_livre = st.text_input("Ou digite o nome/código do produto:", placeholder="Ex: COPO, TAMPA, POTE...")

        df_resultado = pd.DataFrame()

        if produto_selecionado != "-- Selecione um produto --":
            df_resultado = df_banco[df_banco["produto_padronizado"] == produto_selecionado].copy()
        elif busca_livre.strip():
            termo = busca_livre.strip().lower()
            df_resultado = df_banco[
                df_banco["produto_padronizado"].str.lower().str.contains(termo, na=False) |
                df_banco["descricao_original"].str.lower().str.contains(termo, na=False) |
                df_banco["codigo_fornecedor"].str.lower().str.contains(termo, na=False)
            ].copy()

        if not df_resultado.empty:
            # Ordena do Menor para o Maior Preço
            df_resultado = df_resultado.sort_values(by="preco", ascending=True)

            st.markdown("---")
            
            melhor_opcao = df_resultado.iloc[0]
            pior_opcao = df_resultado.iloc[-1]
            economia = pior_opcao["preco"] - melhor_opcao["preco"]
            
            # Cards de Destaque
            m1, m2, m3 = st.columns(3)
            with m1:
                st.metric(
                    label="🏆 FORNECEDOR MAIS BARATO",
                    value=melhor_opcao["fornecedor"]
                )
            with m2:
                st.metric(
                    label="💵 MENOR PREÇO ENCONTRADO",
                    value=f"R$ {melhor_opcao['preco']:.2f} / {melhor_opcao['unidade']}"
                )
            with m3:
                if len(df_resultado) > 1 and economia > 0:
                    pct = (economia / pior_opcao["preco"]) * 100
                    st.metric(
                        label=f"💡 ECONOMIA EM RELAÇÃO A ({pior_opcao['fornecedor']})",
                        value=f"R$ {economia:.2f}",
                        delta=f"-{pct:.1f}%",
                        delta_color="normal"
                    )
                else:
                    st.metric(
                        label="ℹ️ COMPARATIVO",
                        value="Cadastrado em 1 fornecedor"
                    )

            st.markdown("### 📊 Comparativo Detalhado de Preços")
            
            df_exibir = df_resultado[["fornecedor", "preco", "unidade", "codigo_fornecedor", "descricao_original", "produto_padronizado", "data_atualizacao"]].copy()
            df_exibir.columns = ["Fornecedor", "Preço (R$)", "Unid.", "Código", "Descrição Original na Nota", "Produto Padronizado", "Data Atualização"]

            st.dataframe(
                df_exibir,
                use_container_width=True,
                column_config={
                    "Preço (R$)": st.column_config.NumberColumn(format="R$ %.2f")
                }
            )
        else:
            if produto_selecionado != "-- Selecione um produto --" or busca_livre.strip():
                st.warning("Nenhum produto encontrado com os termos informados.")

# ---------------------------------------------------------
# ABA 3: CADASTROS SALVOS & HISTÓRICO
# ---------------------------------------------------------
with tab3:
    st.subheader("📋 Todos os Produtos Cadastrados")
    
    df_todos = carregar_dados()

    if df_todos.empty:
        st.info("Nenhum registro encontrado no banco de dados.")
    else:
        c_filtro1, c_filtro2 = st.columns(2)
        with c_filtro1:
            fornecedores_filtro = st.multiselect(
                "Filtrar por Fornecedor:",
                options=df_todos["fornecedor"].unique().tolist(),
                default=df_todos["fornecedor"].unique().tolist()
            )
        with c_filtro2:
            busca_cadastros = st.text_input("Filtrar por nome ou código:", key="busca_cad")

        df_cad_filtrado = df_todos[df_todos["fornecedor"].isin(fornecedores_filtro)].copy()
        if busca_cadastros.strip():
            termo_cad = busca_cadastros.strip().lower()
            df_cad_filtrado = df_cad_filtrado[
                df_cad_filtrado["produto_padronizado"].str.lower().str.contains(termo_cad, na=False) |
                df_cad_filtrado["descricao_original"].str.lower().str.contains(termo_cad, na=False) |
                df_cad_filtrado["codigo_fornecedor"].str.lower().str.contains(termo_cad, na=False)
            ]

        st.dataframe(
            df_cad_filtrado[["id", "fornecedor", "codigo_fornecedor", "produto_padronizado", "descricao_original", "unidade", "preco", "data_atualizacao"]],
            use_container_width=True,
            column_config={
                "id": "ID",
                "preco": st.column_config.NumberColumn("Preço (R$)", format="R$ %.2f"),
                "fornecedor": "Fornecedor",
                "codigo_fornecedor": "Código",
                "produto_padronizado": "Produto Padronizado",
                "descricao_original": "Descrição na Nota",
                "unidade": "Unidade",
                "data_atualizacao": "Data Cadastramento"
            }
        )

        st.markdown("---")
        st.subheader("⚙️ Gerenciar Banco de Dados")

        col_del1, col_del2 = st.columns(2)
        with col_del1:
            st.markdown("**Remover um item específico:**")
            item_id = st.number_input("Digite o ID do item para apagar:", min_value=1, step=1)
            if st.button("🗑️ Apagar Item"):
                deletar_item(item_id)
                st.success(f"Item ID {item_id} removido com sucesso!")
                st.rerun()

        with col_del2:
            st.markdown("**Limpar todo o banco:**")
            if st.button("🔥 ZERAR BANCO DE DADOS", type="primary"):
                limpar_banco()
                st.success("Todos os registros foram excluídos com sucesso!")
                st.rerun()