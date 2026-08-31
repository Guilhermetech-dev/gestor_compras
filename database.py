import sqlite3
import pandas as pd

DB_NAME = "compras.db"

def init_db():
    """Cria a tabela no SQLite caso ainda não exista."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS precos_fornecedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fornecedor TEXT NOT NULL,
            codigo_fornecedor TEXT,
            descricao_original TEXT NOT NULL,
            produto_padronizado TEXT NOT NULL,
            unidade TEXT,
            preco REAL NOT NULL,
            data_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def salvar_itens(fornecedor, itens):
    """Insere ou atualiza os preços dos produtos no banco de dados."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    for item in itens:
        cod = str(item.get("codigo_fornecedor", "") or "").strip()
        prod_pad = str(item.get("produto_padronizado", "") or "").strip().upper()
        desc_orig = str(item.get("descricao_original", "") or "").strip()
        un = str(item.get("unidade", "UN") or "UN").strip().upper()
        
        try:
            preco = float(item.get("preco", 0.0))
        except (ValueError, TypeError):
            preco = 0.0

        if not prod_pad and not desc_orig:
            continue

        if not prod_pad:
            prod_pad = desc_orig.upper()

        # Substitui item existente do mesmo fornecedor para atualizar o preço
        if cod:
            cursor.execute("""
                DELETE FROM precos_fornecedores 
                WHERE fornecedor = ? AND codigo_fornecedor = ?
            """, (fornecedor, cod))
        else:
            cursor.execute("""
                DELETE FROM precos_fornecedores 
                WHERE fornecedor = ? AND produto_padronizado = ?
            """, (fornecedor, prod_pad))
        
        cursor.execute("""
            INSERT INTO precos_fornecedores 
            (fornecedor, codigo_fornecedor, descricao_original, produto_padronizado, unidade, preco, data_atualizacao)
            VALUES (?, ?, ?, ?, ?, ?, DATETIME('now', 'localtime'))
        """, (fornecedor, cod, desc_orig, prod_pad, un, preco))
    
    conn.commit()
    conn.close()

def carregar_dados():
    """Retorna todos os dados cadastrados no banco como DataFrame."""
    conn = sqlite3.connect(DB_NAME)
    try:
        df = pd.read_sql_query("SELECT * FROM precos_fornecedores ORDER BY produto_padronizado ASC", conn)
    except Exception:
        df = pd.DataFrame(columns=["id", "fornecedor", "codigo_fornecedor", "descricao_original", "produto_padronizado", "unidade", "preco", "data_atualizacao"])
    conn.close()
    return df

def deletar_item(item_id):
    """Deleta um registro específico pelo ID."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM precos_fornecedores WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()

def limpar_banco():
    """Apaga todos os registros do banco de dados."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM precos_fornecedores")
    conn.commit()
    conn.close()